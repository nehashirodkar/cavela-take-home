from __future__ import annotations
import json
import uuid
from dataclasses import asdict
from decimal import Decimal
from datetime import datetime

from orders.domain.model import Order
from orders.adapters.orm import AggregateRecord, StoredEvent


def _default(obj):
    if isinstance(obj, uuid.UUID):
        return str(obj)
    if isinstance(obj, Decimal):
        return str(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    raise TypeError(f"Cannot serialize {type(obj)}")


def _serialize(event) -> dict:
    return json.loads(json.dumps(asdict(event), default=_default))


class OrderRepository:
    def __init__(self):
        self.seen: list[Order] = []

    def add(self, order: Order) -> None:
        self.seen.append(order)

    def get(self, order_id: uuid.UUID) -> Order:
        stored = StoredEvent.objects.filter(
            aggregate__aggregate_id=order_id
        ).order_by("sequence").select_related("aggregate")
        return Order.from_events(list(stored))
