from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional
from uuid import UUID


@dataclass(frozen=True)
class Event:
    pass


@dataclass(frozen=True)
class OrderCreatedEvent(Event):
    order_id: UUID
    quote_id: int
    supplier_name: str
    product_name: str
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    unit_cost: Optional[Decimal] = None
    shipping_cost: Optional[Decimal] = None
    sample_cost: Optional[Decimal] = None
    minimum_order_quantity: Optional[int] = None
    production_time: Optional[int] = None
    units: Optional[int] = None
