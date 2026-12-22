"""The Django admin accepts only a login made with a password."""

from django.contrib.auth import logout
from django.urls import reverse

from apps.accounts.social import CONNECT_SESSION_FLAG, PORTAL_SESSION_FLAG


class EndPortalSessionOnAdminMiddleware:
    """A social login or a "connect" opens a real Django session, and for a superuser that
    session would open the admin: without a password, from a portal account or a stolen JWT.
    Such a session is ended here; the admin then shows its own login page."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.path.startswith(reverse("admin:index")) and (
            request.session.get(PORTAL_SESSION_FLAG) or request.session.get(CONNECT_SESSION_FLAG)
        ):
            logout(request)
        return self.get_response(request)
