from __future__ import annotations
from typing import Callable, Dict, List, Type, Union

from orders.domain.events import Event, QuoteEditedEvent
from orders.domain.commands import Command, CreateOrderFromQuoteCommand
from orders.service_layer import handlers

Message = Union[Command, Event]

COMMAND_HANDLERS: Dict[Type[Command], Callable] = {
    CreateOrderFromQuoteCommand: handlers.handle_create_order_from_quote,
}

EVENT_HANDLERS: Dict[Type[Event], List[Callable]] = {QuoteEditedEvent: [handlers.handle_quote_edited],}


def handle(message: Message, uow=None) -> str | None:
    if uow is None:
        from orders.service_layer.unit_of_work import DjangoOrderUnitOfWork
        uow = DjangoOrderUnitOfWork()

    queue = [message]
    result = None
    while queue:
        msg = queue.pop(0)
        if isinstance(msg, Command):
            result = _handle_command(msg, uow, queue)
        elif isinstance(msg, Event):
            _handle_event(msg, uow, queue)
    return result


def _handle_command(cmd: Command, uow, queue: list):
    handler = COMMAND_HANDLERS[type(cmd)]
    result = handler(cmd, uow)
    queue.extend(uow.collect_new_events())
    return result


def _handle_event(event: Event, uow, queue: list):
    for handler in EVENT_HANDLERS.get(type(event), []):
        handler(event, uow)
        queue.extend(uow.collect_new_events())
