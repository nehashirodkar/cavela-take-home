from orders.domain.commands import CreateOrderFromQuoteCommand
from orders.domain.model import Order


def handle_create_order_from_quote(cmd: CreateOrderFromQuoteCommand, uow) -> str:
    with uow:
        order = Order.create_from_quote(cmd)
        uow.orders.add(order)
        uow.commit()
    return str(order.id)
