from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/", include("api.urls")),
    path("api/quotes/", include("quotes.urls")),
    path("api/orders/", include("orders.urls")),
]
