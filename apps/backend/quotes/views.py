from rest_framework.generics import ListAPIView, RetrieveAPIView
from .models import Quote
from .serializers import QuoteSerializer, QuoteDetailSerializer


class QuoteListView(ListAPIView):
    queryset = Quote.objects.all()
    serializer_class = QuoteSerializer


class QuoteDetailView(RetrieveAPIView):
    queryset = Quote.objects.all()
    serializer_class = QuoteDetailSerializer
