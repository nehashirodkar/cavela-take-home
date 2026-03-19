from django.urls import path
from orders.entrypoints.views import OrderListCreateView, OrderDetailView

urlpatterns = [
    path("", OrderListCreateView.as_view()),
    path("<uuid:pk>/", OrderDetailView.as_view()),
]
