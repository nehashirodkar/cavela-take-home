from rest_framework import serializers
from orders.projections.models import OrderReadModel


class OrderReadModelSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderReadModel
        fields = "__all__"
