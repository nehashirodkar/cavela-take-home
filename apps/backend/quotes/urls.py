from django.urls import path
from .views import QuoteListCreateView, QuoteDetailView

urlpatterns = [
    path("", QuoteListCreateView.as_view()),
    path("<int:pk>/", QuoteDetailView.as_view()),
]
