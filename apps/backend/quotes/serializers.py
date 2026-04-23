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


class QuoteCreateFromTextSerializer(serializers.Serializer):
    """Incoming payload for POST /api/quotes/ — just the free-form text."""
    text = serializers.CharField(min_length=10, max_length=10000)



class QuoteEditFromTextSerializer(serializers.Serializer):
    """Incoming payload for POST /api/quotes/<id>/edit/ — free-form edit text."""
    text = serializers.CharField(min_length=3, max_length=10000)



class QuoteRecommendFromTextSerializer(serializers.Serializer):
    """Incoming payload for POST /api/quotes/recommend/ — free-form sourcing brief."""
    text = serializers.CharField(min_length=3, max_length=10000)