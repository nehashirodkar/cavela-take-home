from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from orders.domain.events import QuoteEditedEvent
from orders.service_layer import messagebus as orders_messagebus

from .llm import ExtractionError, extract_quote_fields, extract_quote_patch
from .models import Quote
from .serializers import (
    QuoteCreateFromTextSerializer,
    QuoteDetailSerializer,
    QuoteEditFromTextSerializer,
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
