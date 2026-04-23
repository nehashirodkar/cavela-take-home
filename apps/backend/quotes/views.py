from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.domain.events import QuoteEditedEvent
from orders.service_layer import messagebus as orders_messagebus

from .llm import ExtractionError, extract_quote_fields, extract_quote_patch, recommend_quotes
from .models import Quote
from .serializers import (
    QuoteCreateFromTextSerializer,
    QuoteDetailSerializer,
    QuoteEditFromTextSerializer,
    QuoteRecommendFromTextSerializer,
    QuoteSerializer,
)


# Fields the edit flow is allowed to touch. Kept in sync with the orders
# aggregate's _QUOTE_PROPAGATED_FIELDS so both sides agree on what flows
# through. Intentionally does NOT include `status`, timestamps, or id.
EDITABLE_QUOTE_FIELDS = (
    "supplier_name",
    "product_name",
    "unit_cost",
    "shipping_cost",
    "sample_cost",
    "minimum_order_quantity",
    "production_time",
)


class QuoteListCreateView(APIView):
    """
    GET  /api/quotes/  -> list all quotes
    POST /api/quotes/  -> create a Quote from free-form text via Claude
    """

    def get(self, request):
        quotes = Quote.objects.all()
        return Response(QuoteSerializer(quotes, many=True).data)

    def post(self, request):
        payload = QuoteCreateFromTextSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        try:
            fields = extract_quote_fields(payload.validated_data["text"])
        except ExtractionError as e:
            return Response(
                {"error": "Could not extract quote from text.", "detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        quote = Quote.objects.create(status=Quote.Status.DRAFT, **fields)
        return Response(
            QuoteDetailSerializer(quote).data,
            status=status.HTTP_201_CREATED,
        )


class QuoteDetailView(RetrieveAPIView):
    queryset = Quote.objects.all()
    serializer_class = QuoteDetailSerializer


class QuoteEditView(APIView):
    """
    POST /api/quotes/<id>/edit/ — apply a natural-language edit to a Quote.

    Flow:
      1. Load the quote (404 if missing).
      2. Validate the {"text": "..."} payload.
      3. Ask Claude for a patch (only changed fields).
      4. Whitelist to editable fields; 400 if empty.
      5. Save the Quote changes.
      6. Emit QuoteEditedEvent onto the orders message bus. The bus
         fans it out to every Order linked to this quote_id, appends
         an OrderUpdatedFromQuoteEvent to each order's stream, and
         runs the projection that patches OrderReadModel — all atomic.
    """

    def post(self, request, pk):
        try:
            quote = Quote.objects.get(pk=pk)
        except Quote.DoesNotExist:
            return Response(status=status.HTTP_404_NOT_FOUND)

        payload = QuoteEditFromTextSerializer(data=request.data)
        payload.is_valid(raise_exception=True)

        # Snapshot only editable fields — Claude doesn't need to see status
        # or timestamps, and we don't want it tempted to touch them.
        current = {f: getattr(quote, f) for f in EDITABLE_QUOTE_FIELDS}

        try:
            raw_patch = extract_quote_patch(current, payload.validated_data["text"])
        except ExtractionError as e:
            return Response(
                {"error": "Could not apply edit.", "detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Hard whitelist — defense in depth. Even if Claude returned a
        # surprise field, it's dropped here.
        patch = {k: v for k, v in raw_patch.items() if k in EDITABLE_QUOTE_FIELDS}

        if not patch:
            return Response(
                {"error": "No editable fields were produced by this instruction."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Apply to the Quote row.
        for field_name, value in patch.items():
            setattr(quote, field_name, value)
        quote.save(update_fields=list(patch.keys()) + ["updated_at"])

        # Emit the propagation event. The orders bus does everything
        # downstream — find affected orders, append per-order event,
        # commit, project. All in one call.
        orders_messagebus.handle(
            QuoteEditedEvent(quote_id=quote.pk, changes=patch)
        )

        # UX feedback: how many orders just got patched?
        from orders.projections.models import OrderReadModel
        affected = OrderReadModel.objects.filter(quote_id=quote.pk).count()

        return Response(
            {
                "quote": QuoteDetailSerializer(quote).data,
                "changes": patch,
                "orders_affected": affected,
            },
            status=status.HTTP_200_OK,
        )
    


# ----------------------------------------------------------------------------
# Part 1b — quote recommendation
# ----------------------------------------------------------------------------

def _catalog_entry(quote: Quote) -> dict:
    """Compact summary we send to Claude for each quote. No timestamps, no
    status — Claude doesn't need them for picking, and smaller = cheaper."""
    return {
        "id": quote.id,
        "supplier_name": quote.supplier_name,
        "product_name": quote.product_name,
        "unit_cost": quote.unit_cost,
        "shipping_cost": quote.shipping_cost,
        "sample_cost": quote.sample_cost,
        "minimum_order_quantity": quote.minimum_order_quantity,
        "production_time": quote.production_time,
    }


def _min_commit_cost(quote: Quote):
    """
    Minimum-commit cost = unit_cost × MOQ + shipping_cost.
    The smallest $ amount a buyer would have to commit to take this supplier
    up on their quote. Returns None if we can't compute (missing fields).
    """
    if quote.unit_cost is None or quote.minimum_order_quantity is None:
        return None
    total = quote.unit_cost * quote.minimum_order_quantity
    if quote.shipping_cost is not None:
        total += quote.shipping_cost
    return total


class QuoteRecommendView(APIView):
    """
    POST /api/quotes/recommend/ — recommend up to 3 quotes for a brief.

    Flow:
      1. Validate {"text": "..."} payload.
      2. Pull all quotes from the catalog.
      3. Send a compact summary + the brief to Claude; it picks up to 3.
      4. For each pick, enrich with full quote data + min_commit_cost.
      5. Return ranked list (best-first, as Claude ordered them).

    Empty catalog → empty recommendations, 200.
    Claude returns zero picks → empty recommendations, 200 (valid "nothing fits").
    """

    def post(self, request):
        payload = QuoteRecommendFromTextSerializer(data=request.data)
        payload.is_valid(raise_exception=True)
        brief = payload.validated_data["text"]

        quotes = list(Quote.objects.all())
        if not quotes:
            return Response({"query": brief, "recommendations": []})

        catalog = [_catalog_entry(q) for q in quotes]

        try:
            picks = recommend_quotes(brief, catalog)
        except ExtractionError as e:
            return Response(
                {"error": "Could not generate recommendations.", "detail": str(e)},
                status=status.HTTP_502_BAD_GATEWAY,
            )

        quotes_by_id = {q.id: q for q in quotes}
        recommendations = []
        for pick in picks:
            quote = quotes_by_id.get(pick.get("quote_id"))
            if quote is None:
                # Claude hallucinated an ID not in the catalog. Skip rather
                # than 500 — one bad pick shouldn't nuke the whole response.
                continue
            recommendations.append({
                "quote": QuoteDetailSerializer(quote).data,
                "min_commit_cost": _min_commit_cost(quote),
                "reason": pick.get("reason", ""),
            })

        return Response({"query": brief, "recommendations": recommendations})    
