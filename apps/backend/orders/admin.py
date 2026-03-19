from django.contrib import admin
from orders.adapters.orm import AggregateRecord, StoredEvent
from orders.projections.models import OrderReadModel


@admin.register(AggregateRecord)
class AggregateRecordAdmin(admin.ModelAdmin):
    list_display = ("aggregate_id", "aggregate_type", "version")
    readonly_fields = ("aggregate_id", "aggregate_type", "version")


@admin.register(StoredEvent)
class StoredEventAdmin(admin.ModelAdmin):
    list_display = ("aggregate", "event_type", "sequence", "occurred_at")
    list_filter = ("event_type",)
    readonly_fields = ("aggregate", "event_type", "event_data", "sequence", "occurred_at")


@admin.register(OrderReadModel)
class OrderReadModelAdmin(admin.ModelAdmin):
    list_display = ("id", "product_name", "supplier_name", "quote_id", "unit_cost", "created_at")
    readonly_fields = ("id", "created_at")
    search_fields = ("product_name", "supplier_name")
