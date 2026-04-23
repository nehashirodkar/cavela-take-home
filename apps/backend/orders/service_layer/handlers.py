from orders.domain.commands import CreateOrderFromQuoteCommand
from orders.domain.events import QuoteEditedEvent
from orders.domain.model import Order


def handle_create_order_from_quote(cmd: CreateOrderFromQuoteCommand, uow) -> str:
    with uow:
        order = Order.create_from_quote(cmd)
        uow.orders.add(order)
        uow.commit()
    return str(order.id)


def handle_quote_edited(event: QuoteEditedEvent, uow) -> None:
    """
    Fan out a QuoteEditedEvent to every Order created from this quote.

    The `with uow:` wraps the whole body (including the no-op path where
    no orders are linked) so the UoW's _committed_events attribute is
    always initialized before the message bus calls collect_new_events().
    """
    from orders.projections.models import OrderReadModel  # local import to avoid circular

    with uow:
        affected_ids = list(
            OrderReadModel.objects.filter(quote_id=event.quote_id).values_list("id", flat=True)
        )
        if not affected_ids:
            return  # no orders linked — UoW exits clean, no commit needed

        for order_id in affected_ids:
            order = uow.orders.get(order_id)
            order.apply_quote_changes(event.quote_id, event.changes)
            uow.orders.add(order)
        uow.commit()