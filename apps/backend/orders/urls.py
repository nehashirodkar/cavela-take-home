from django.urls import path
from orders.entrypoints.views import OrderDetailView, OrderHistoryView, OrderListCreateView

urlpatterns = [
    path("", OrderListCreateView.as_view()),
    path("<uuid:pk>/", OrderDetailView.as_view()),
    path("<uuid:pk>/history/", OrderHistoryView.as_view()),
]