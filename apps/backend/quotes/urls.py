from django.urls import path
from .views import QuoteDetailView, QuoteEditView, QuoteListCreateView

urlpatterns = [
    path("", QuoteListCreateView.as_view()),
    path("<int:pk>/", QuoteDetailView.as_view()),
    path("<int:pk>/edit/", QuoteEditView.as_view()),
]