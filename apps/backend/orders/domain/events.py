from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any, Dict, Optional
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



@dataclass(frozen=True)
class QuoteEditedEvent(Event):
    """
    Cross-module signal: a Quote was edited via NL. Emitted by the quotes
    module onto the orders message bus so affected orders can propagate.

    `changes` is a dict of only the fields that actually changed on the
    Quote (e.g. {"unit_cost": 3.20, "minimum_order_quantity": 1000}).
    """
    quote_id: int
    changes: Dict[str, Any]
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass(frozen=True)
class OrderUpdatedFromQuoteEvent(Event):
    """
    Per-order event: the linked Quote was edited and these fields flowed
    through. One of these is appended to each affected order's event
    stream — this is the row that StoredEvent saves, and what Part 2b's
    timeline will render.
    """
    order_id: UUID
    quote_id: int
    changes: Dict[str, Any]
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
