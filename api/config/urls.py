from allauth.urls import build_provider_urlpatterns
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import URLPattern, URLResolver, include, path

from apps.core.views import health


def _portal_routes(patterns: list) -> list:
    """allauth's portal routes without Google's extra `login/token/` (a sign-in from an ID token
    that skips our CSRF token and the OAuth state). We start every flow our own way."""
    routes = []
    for entry in patterns:
        if isinstance(entry, URLResolver):
            routes.append(path(str(entry.pattern), include(_portal_routes(entry.url_patterns))))
        elif not (isinstance(entry, URLPattern) and entry.name == "google_login_by_token"):
            routes.append(entry)
    return routes


urlpatterns = [
    path("health", health),
    # Only the routes of the portals (/accounts/<portal>/login/ and .../login/callback/), not
    # include("allauth.urls"): its login, signup and password pages would be a second way in,
    # beside our own endpoints (/auth/login, /auth/register)
    path("accounts/", include(_portal_routes(build_provider_urlpatterns()))),
    path("", include("apps.accounts.urls")),  # /auth/..., /users
    path("", include("apps.catalog.urls")),  # /categories, /products
    path("", include("apps.community.urls")),  # /products/{id}/comments, /comments/...
    path("", include("apps.gallery.urls")),  # /products/{id}/images
    path("", include("apps.notifications.urls")),  # /notifications
    path("", include("apps.orders.urls")),  # /cart, /orders
    path("", include("apps.themes.urls")),  # /theme, /themes
    path("admin/", admin.site.urls),  # Django admin: developer tool only
]

# Uploaded files, development only: static() adds nothing when DEBUG is False. In production
# a web server or an object storage serves them
urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

handler404 = "apps.core.views.not_found"
handler500 = "apps.core.views.server_error"
