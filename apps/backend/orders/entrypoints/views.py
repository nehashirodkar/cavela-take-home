from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status

from quotes.models import Quote
from orders.domain.commands import CreateOrderFromQuoteCommand
from orders.service_layer import messagebus
from orders.service_layer.unit_of_work import DjangoOrderUnitOfWork
from orders.projections.models import OrderReadModel
from orders.adapters.orm import StoredEvent
from orders.entrypoints.serializers import OrderReadModelSerializer, StoredEventSerializer


class OrderDetailView(APIView):
    def get(self, request, pk):
        try:
            order = OrderReadModel.objects.get(pk=pk)
        except OrderReadModel.DoesNotExist:
            return Response({"error": "Order not found"}, status=status.HTTP_404_NOT_FOUND)
        return Response(OrderReadModelSerializer(order).data)


class OrderListCreateView(APIView):
    def get(self, request):
        orders = OrderReadModel.objects.all()
        return Response(OrderReadModelSerializer(orders, many=True).data)

    def post(self, request):
        quote_id = request.data.get("quote_id")
        try:
            quote = Quote.objects.get(pk=quote_id)
        except Quote.DoesNotExist:
            return Response({"error": "Quote not found"}, status=status.HTTP_404_NOT_FOUND)

        cmd = CreateOrderFromQuoteCommand(
            quote_id=quote.id,
            supplier_name=quote.supplier_name,
            product_name=quote.product_name,
            unit_cost=quote.unit_cost,
            shipping_cost=quote.shipping_cost,
            sample_cost=quote.sample_cost,
            minimum_order_quantity=quote.minimum_order_quantity,
            production_time=quote.production_time,
            units=request.data.get("units"),
        )
        order_id = messagebus.handle(cmd, DjangoOrderUnitOfWork())
        return Response({"order_id": order_id}, status=status.HTTP_201_CREATED)
    
class OrderHistoryView(APIView):
    """
    GET /api/orders/<uuid>/history/ — full event stream for one order.

    Returns the list of StoredEvents for the aggregate, ordered by
    sequence (oldest first). 404 if no aggregate exists for that UUID.
    """

    def get(self, request, pk):
        events = StoredEvent.objects.filter(
            aggregate__aggregate_id=pk
        ).order_by("sequence")

        if not events.exists():
            return Response(
                {"error": "Order not found or has no events."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(StoredEventSerializer(events, many=True).data)    
