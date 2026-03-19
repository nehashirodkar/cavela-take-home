from django.db import models


class Quote(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        READY = "ready", "Ready"
        SURFACED = "surfaced", "Surfaced to customer"

    # Metadata
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    # Status
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.DRAFT)

    # Supplier & product
    supplier_name = models.CharField(max_length=255)
    product_name = models.CharField(max_length=255)

    # Costs
    unit_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    shipping_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)
    sample_cost = models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)

    # Order details
    minimum_order_quantity = models.PositiveIntegerField(null=True, blank=True)
    production_time = models.PositiveIntegerField(null=True, blank=True, help_text="Production time in days")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.product_name} — {self.supplier_name} ({self.get_status_display()})"
