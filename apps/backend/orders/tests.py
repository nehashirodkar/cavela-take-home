"""
Tests target the event-sourcing layer directly — the piece that's most
likely to silently break (see DECISIONS.md: the projection bug we hit
mid-build). LLM calls are intentionally NOT exercised here: they're
mocked at the boundary in `quotes/llm.py` and adding stubs would mostly
test the stubs. Instead we dispatch domain events straight onto the
message bus, which is how the rest of the system talks to it anyway.

Two things under test:
  1. Part 2a propagation — QuoteEditedEvent fans out to every linked
     order, writing a StoredEvent AND updating the OrderReadModel,
     with the aggregate's diff filter suppressing no-op changes.
  2. Part 2b history endpoint — /api/orders/<uuid>/history/ returns
     the stream in sequence order, with shaped payloads, and 404s on
     an unknown order.
"""
from __future__ import annotations

import uuid
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APIClient

from orders.adapters.orm import StoredEvent
from orders.domain.commands import CreateOrderFromQuoteCommand
from orders.domain.events import QuoteEditedEvent
from orders.projections.models import OrderReadModel
from orders.service_layer import messagebus as orders_bus


def _create_order(quote_id: int = 42, **overrides) -> str:
    """Helper: dispatch a CreateOrderFromQuoteCommand, return order UUID."""
    defaults = dict(
        quote_id=quote_id,
        supplier_name="Acme Co",
        product_name="Widget",
        unit_cost=Decimal("2.50"),
        shipping_cost=Decimal("100.00"),
        sample_cost=Decimal("10.00"),
        minimum_order_quantity=500,
        production_time=30,
        units=1000,
    )
    defaults.update(overrides)
    return orders_bus.handle(CreateOrderFromQuoteCommand(**defaults))


class QuoteEditPropagationTests(TestCase):
    """
    Part 2a: dispatching a QuoteEditedEvent must update every order
    linked to that quote, in both the event log and the read model.
    """

    def test_edit_propagates_to_every_linked_order(self):
        quote_id = 42
        order_a_id = _create_order(quote_id=quote_id)
        order_b_id = _create_order(quote_id=quote_id)
        # A third order on a DIFFERENT quote must NOT be touched.
        other_order_id = _create_order(quote_id=999)

        changes = {
            "unit_cost": Decimal("3.20"),
            "minimum_order_quantity": 1000,
        }
        orders_bus.handle(QuoteEditedEvent(quote_id=quote_id, changes=changes))

        # Read model caught up for the two linked orders.
        for oid in (order_a_id, order_b_id):
            row = OrderReadModel.objects.get(id=oid)
            self.assertEqual(row.unit_cost, Decimal("3.20"))
            self.assertEqual(row.minimum_order_quantity, 1000)

        # Unrelated order untouched.
        other = OrderReadModel.objects.get(id=other_order_id)
        self.assertEqual(other.unit_cost, Decimal("2.50"))
        self.assertEqual(other.minimum_order_quantity, 500)

        # Exactly one OrderUpdatedFromQuoteEvent per linked order; none
        # for the unrelated one.
        for oid in (order_a_id, order_b_id):
            updates = StoredEvent.objects.filter(
                aggregate__aggregate_id=oid,
                event_type="OrderUpdatedFromQuoteEvent",
            )
            self.assertEqual(updates.count(), 1)
            payload = updates.first().event_data
            self.assertEqual(payload["changes"]["unit_cost"], "3.20")
            self.assertEqual(payload["changes"]["minimum_order_quantity"], 1000)

        self.assertFalse(
            StoredEvent.objects.filter(
                aggregate__aggregate_id=other_order_id,
                event_type="OrderUpdatedFromQuoteEvent",
            ).exists()
        )

    def test_edit_with_no_real_diff_emits_nothing(self):
        """
        Defense in depth: even if the view-level whitelist lets through
        a patch whose values already match current state (LLM echo),
        the aggregate's diff filter must suppress the event.
        """
        quote_id = 7
        order_id = _create_order(
            quote_id=quote_id,
            unit_cost=Decimal("2.50"),
            minimum_order_quantity=500,
        )

        # Same values as at creation — should be a no-op.
        orders_bus.handle(QuoteEditedEvent(
            quote_id=quote_id,
            changes={
                "unit_cost": Decimal("2.50"),
                "minimum_order_quantity": 500,
            },
        ))

        updates = StoredEvent.objects.filter(
            aggregate__aggregate_id=order_id,
            event_type="OrderUpdatedFromQuoteEvent",
        )
        self.assertEqual(updates.count(), 0)


class OrderHistoryEndpointTests(TestCase):
    """
    Part 2b: GET /api/orders/<uuid>/history/ must render the full
    stream in sequence order, with the serializer-shaped payloads.
    """

    def setUp(self):
        self.client = APIClient()

    def test_history_returns_events_in_sequence(self):
        quote_id = 100
        order_id = _create_order(quote_id=quote_id)

        orders_bus.handle(QuoteEditedEvent(
            quote_id=quote_id,
            changes={"unit_cost": Decimal("4.00")},
        ))

        resp = self.client.get(f"/api/orders/{order_id}/history/")
        self.assertEqual(resp.status_code, 200)
        events = resp.json()

        self.assertEqual(len(events), 2)

        # First event: creation, with commercial terms in payload.
        self.assertEqual(events[0]["sequence"], 1)
        self.assertEqual(events[0]["event_type"], "OrderCreatedEvent")
        self.assertEqual(events[0]["description"], "Order created from quote")
        self.assertEqual(events[0]["payload"]["supplier_name"], "Acme Co")
        self.assertEqual(events[0]["payload"]["product_name"], "Widget")

        # Second event: update, payload has only the {changes: ...} key.
        self.assertEqual(events[1]["sequence"], 2)
        self.assertEqual(events[1]["event_type"], "OrderUpdatedFromQuoteEvent")
        self.assertEqual(events[1]["description"], "Updated by quote edit")
        self.assertEqual(set(events[1]["payload"].keys()), {"changes"})
        self.assertEqual(events[1]["payload"]["changes"], {"unit_cost": "4.00"})

    def test_history_returns_404_for_unknown_order(self):
        bogus = uuid.uuid4()
        resp = self.client.get(f"/api/orders/{bogus}/history/")
        self.assertEqual(resp.status_code, 404)
