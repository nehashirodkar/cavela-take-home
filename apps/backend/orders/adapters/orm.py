import uuid
from django.db import models


class AggregateRecord(models.Model):
    """One row per aggregate instance. Tracks current version."""
    aggregate_id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    aggregate_type = models.CharField(max_length=100)
    version = models.PositiveIntegerField(default=0)

    class Meta:
        app_label = "orders"

    def __str__(self):
        return f"{self.aggregate_type}:{self.aggregate_id} v{self.version}"


class StoredEvent(models.Model):
    """Append-only event log. One row per domain event."""
    aggregate = models.ForeignKey(
        AggregateRecord,
        on_delete=models.CASCADE,
        related_name="stored_events",
    )
    event_type = models.CharField(max_length=200)
    event_data = models.JSONField()
    sequence = models.PositiveIntegerField()
    occurred_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        app_label = "orders"
        unique_together = [("aggregate", "sequence")]
        ordering = ["aggregate", "sequence"]

    def __str__(self):
        return f"{self.event_type} on {self.aggregate_id} seq={self.sequence}"
