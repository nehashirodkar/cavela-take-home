from rest_framework import serializers
from .models import Quote


class QuoteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quote
        fields = [
            "id",
            "status",
            "supplier_name",
            "product_name",
            "unit_cost",
            "created_at",
            "updated_at",
        ]


class QuoteDetailSerializer(serializers.ModelSerializer):
    class Meta:
        model = Quote
        fields = "__all__"
