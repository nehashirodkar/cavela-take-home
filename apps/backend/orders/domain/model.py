from __future__ import annotations
import uuid
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Optional, List

from orders.domain import events as domain_events
from orders.domain.commands import CreateOrderFromQuoteCommand


@dataclass
class Order:
    id: uuid.UUID
    quote_id: int
    supplier_name: str
    product_name: str
    unit_cost: Optional[Decimal] = None
    shipping_cost: Optional[Decimal] = None
    sample_cost: Optional[Decimal] = None
    minimum_order_quantity: Optional[int] = None
    production_time: Optional[int] = None
    units: Optional[int] = None
    version: int = 0
    events: List[domain_events.Event] = field(default_factory=list, repr=False)

    @classmethod
    def create_from_quote(cls, cmd: CreateOrderFromQuoteCommand) -> Order:
        order_id = uuid.uuid4()
        order = cls(
            id=order_id,
            quote_id=cmd.quote_id,
            supplier_name=cmd.supplier_name,
            product_name=cmd.product_name,
            unit_cost=cmd.unit_cost,
            shipping_cost=cmd.shipping_cost,
            sample_cost=cmd.sample_cost,
            minimum_order_quantity=cmd.minimum_order_quantity,
            production_time=cmd.production_time,
            units=cmd.units,
        )
        order.events.append(
            domain_events.OrderCreatedEvent(
                order_id=order_id,
                quote_id=cmd.quote_id,
                supplier_name=cmd.supplier_name,
                product_name=cmd.product_name,
                unit_cost=cmd.unit_cost,
                shipping_cost=cmd.shipping_cost,
                sample_cost=cmd.sample_cost,
                minimum_order_quantity=cmd.minimum_order_quantity,
                production_time=cmd.production_time,
                units=cmd.units,
            )
        )
        return order
    
        # Fields a Quote edit is allowed to change on the Order aggregate.
    # Status, units, timestamps, and id are NOT in this list — those
    # aren't "copied down from the quote."
    _QUOTE_PROPAGATED_FIELDS = (
        "supplier_name",
        "product_name",
        "unit_cost",
        "shipping_cost",
        "sample_cost",
        "minimum_order_quantity",
        "production_time",
    )

    def apply_quote_changes(self, quote_id: int, changes: dict) -> None:
        """
        Apply a Quote-driven edit to this Order. Records ONE
        OrderUpdatedFromQuoteEvent carrying only fields that actually
        differ from current state — so the event log stays meaningful
        and the Part 2b timeline doesn't show no-op edits.
        """
        actual_changes = {}
        for field_name in self._QUOTE_PROPAGATED_FIELDS:
            if field_name not in changes:
                continue
            new_value = changes[field_name]
            current_value = getattr(self, field_name)
            if new_value != current_value:
                actual_changes[field_name] = new_value

        if not actual_changes:
            return  # no real diff — don't write a no-op event

        # Mutate in-memory state so callers see the new values immediately.
        for field_name, value in actual_changes.items():
            setattr(self, field_name, value)

        # Queue the event. UoW.commit() will persist it to StoredEvent.
        self.events.append(
            domain_events.OrderUpdatedFromQuoteEvent(
                order_id=self.id,
                quote_id=quote_id,
                changes=actual_changes,
            )
        )

    def collect_events(self) -> List[domain_events.Event]:
        evts, self.events = self.events[:], []
        return evts

    @classmethod
    def from_events(cls, stored_events) -> Order:
        order = None
        for se in stored_events:
            order = cls._apply(order, se)
        if order is None:
            raise ValueError("Cannot reconstruct Order: no events")
        return order

    @classmethod
    def _apply(cls, order: Optional[Order], se) -> Order:
        d = se.event_data
        if se.event_type == "OrderCreatedEvent":
            return cls(
                id=uuid.UUID(d["order_id"]),
                quote_id=d["quote_id"],
                supplier_name=d["supplier_name"],
                product_name=d["product_name"],
                unit_cost=Decimal(str(d["unit_cost"])) if d.get("unit_cost") is not None else None,
                shipping_cost=Decimal(str(d["shipping_cost"])) if d.get("shipping_cost") is not None else None,
                sample_cost=Decimal(str(d["sample_cost"])) if d.get("sample_cost") is not None else None,
                minimum_order_quantity=d.get("minimum_order_quantity"),
                production_time=d.get("production_time"),
                units=d.get("units"),
                version=se.sequence,
            )
        if se.event_type == "OrderUpdatedFromQuoteEvent":
            if order is None:
                raise ValueError("OrderUpdatedFromQuoteEvent before OrderCreatedEvent")
            changes = d.get("changes") or {}
            for field_name, value in changes.items():
            # Decimals were serialized as strings — cast them back.
                if field_name in ("unit_cost", "shipping_cost", "sample_cost") and value is not None:
                    value = Decimal(str(value))
                setattr(order, field_name, value)
            order.version = se.sequence
            return order
        raise ValueError(f"Unknown event type: {se.event_type}")
