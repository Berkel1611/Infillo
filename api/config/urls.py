from django.contrib import admin
from django.urls import include, path

from apps.core.views import health

urlpatterns = [
    path("health", health),
    path("", include("apps.accounts.urls")),  # /auth/..., /users
    path("", include("apps.catalog.urls")),  # /categories, /products
    path("", include("apps.community.urls")),  # /products/{id}/comments, /comments/...
    path("", include("apps.notifications.urls")),  # /notifications
    path("admin/", admin.site.urls),  # Django admin: developer tool only
]

handler404 = "apps.core.views.not_found"
handler500 = "apps.core.views.server_error"
