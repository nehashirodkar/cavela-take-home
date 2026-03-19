from orders.domain.events import OrderCreatedEvent
from orders.projections.models import OrderReadModel


def on_order_created(event: OrderCreatedEvent) -> None:
    OrderReadModel.objects.create(
        id=event.order_id,
        quote_id=event.quote_id,
        supplier_name=event.supplier_name,
        product_name=event.product_name,
        unit_cost=event.unit_cost,
        shipping_cost=event.shipping_cost,
        sample_cost=event.sample_cost,
        minimum_order_quantity=event.minimum_order_quantity,
        production_time=event.production_time,
        units=event.units,
        created_at=event.occurred_at,
    )
