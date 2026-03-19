from django.contrib import admin
from .models import Quote


@admin.register(Quote)
class QuoteAdmin(admin.ModelAdmin):
    list_display = (
        "product_name",
        "supplier_name",
        "status",
        "unit_cost",
        "minimum_order_quantity",
        "production_time",
        "created_at",
    )
    list_filter = ("status",)
    search_fields = ("product_name", "supplier_name")
    readonly_fields = ("created_at", "updated_at")
    fieldsets = (
        (None, {
            "fields": ("status", "supplier_name", "product_name"),
        }),
        ("Costs", {
            "fields": ("unit_cost", "shipping_cost", "sample_cost"),
        }),
        ("Order details", {
            "fields": ("minimum_order_quantity", "production_time"),
        }),
        ("Timestamps", {
            "fields": ("created_at", "updated_at"),
        }),
    )
