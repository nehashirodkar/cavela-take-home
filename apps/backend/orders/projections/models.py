import uuid
from django.db import models


class OrderReadModel(models.Model):
    """Denormalized read model for fast queries. Built from domain events."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    quote_id = models.IntegerField()
    supplier_name = models.CharField(max_length=255)
    product_name = models.CharField(max_length=255)
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    shipping_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sample_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    minimum_order_quantity = models.PositiveIntegerField(null=True, blank=True)
    production_time = models.PositiveIntegerField(null=True, blank=True)
    units = models.PositiveIntegerField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        app_label = "orders"
        ordering = ["-created_at"]

    def __str__(self):
        return f"Order {self.id} — {self.product_name}"
