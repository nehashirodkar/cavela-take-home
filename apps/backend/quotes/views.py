from rest_framework import status
from rest_framework.generics import RetrieveAPIView
from rest_framework.response import Response
from rest_framework.views import APIView

from .llm import ExtractionError, extract_quote_fields
from .models import Quote
from .serializers import (
    QuoteCreateFromTextSerializer,
    QuoteDetailSerializer,
    QuoteSerializer,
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
