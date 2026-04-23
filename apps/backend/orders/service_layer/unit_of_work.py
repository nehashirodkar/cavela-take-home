from django.db import transaction
from orders.adapters.repository import OrderRepository, _serialize
from orders.adapters.orm import AggregateRecord, StoredEvent


class DjangoOrderUnitOfWork:
    def __enter__(self):
        self.orders = OrderRepository()
        self._committed_events = []
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

    def commit(self):
        with transaction.atomic():
            for order in self.orders.seen:
                events = order.collect_events()
                if not events:
                    continue
                record, _ = AggregateRecord.objects.get_or_create(
                    aggregate_id=order.id,
                    defaults={"aggregate_type": "Order", "version": 0},
                )
                for event in events:
                    record.version += 1
                    StoredEvent.objects.create(
                        aggregate=record,
                        event_type=type(event).__name__,
                        event_data=_serialize(event),
                        sequence=record.version,
                    )
                    self._committed_events.append(event)
                record.save(update_fields=["version"])
            # Run projections inside the same atomic block
            self._run_projections()

    def _run_projections(self):
        from orders.projections import updaters
        from orders.domain.events import OrderCreatedEvent, OrderUpdatedFromQuoteEvent
        for event in self._committed_events:
            if isinstance(event, OrderCreatedEvent):
                updaters.on_order_created(event)
            elif isinstance(event, OrderUpdatedFromQuoteEvent):
                updaters.on_order_updated_from_quote(event)

    def collect_new_events(self):
        """Yield committed events so the message bus can dispatch to other handlers."""
        yield from self._committed_events
        self._committed_events = []
