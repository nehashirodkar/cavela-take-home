from rest_framework import serializers
from orders.adapters.orm import StoredEvent
from orders.projections.models import OrderReadModel


class OrderReadModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderReadModel
        fields = "__all__"


# Human-readable label per event type. If an event type isn't listed
# here, we fall back to its class name — so adding a new event to the
# domain won't break this endpoint, it'll just look technical until
# someone adds a friendly label.
_EVENT_LABELS = {
    "OrderCreatedEvent": "Order created from quote",
    "OrderUpdatedFromQuoteEvent": "Updated by quote edit",
}


class StoredEventSerializer(serializers.ModelSerializer):
    """
    Serializes a single StoredEvent for the order history timeline.
    Intentionally strips out IDs that duplicate the URL (`order_id`) and
    re-keys on the domain meaning, not the storage schema.
    """
    description = serializers.SerializerMethodField()
    payload = serializers.SerializerMethodField()

    class Meta:
        model = StoredEvent
        fields = ["sequence", "event_type", "occurred_at", "description", "payload"]

    def get_description(self, obj):
        return _EVENT_LABELS.get(obj.event_type, obj.event_type)

    def get_payload(self, obj):
        # For update events, surface the `changes` dict directly — that's
        # what the UI wants to render inline ("unit_cost: 3.20 → 5.50").
        if obj.event_type == "OrderUpdatedFromQuoteEvent":
            return {"changes": obj.event_data.get("changes", {})}

        # For creation, show the commercial terms at birth. Skip the
        # UUID / quote_id / occurred_at duplication.
        if obj.event_type == "OrderCreatedEvent":
            d = obj.event_data
            return {
                "supplier_name": d.get("supplier_name"),
                "product_name": d.get("product_name"),
                "unit_cost": d.get("unit_cost"),
                "shipping_cost": d.get("shipping_cost"),
                "sample_cost": d.get("sample_cost"),
                "minimum_order_quantity": d.get("minimum_order_quantity"),
                "production_time": d.get("production_time"),
                "units": d.get("units"),
            }

        # Unknown event type — return raw data, let the frontend deal.
        return obj.event_data