from allauth.socialaccount.adapter import get_adapter as get_socialaccount_adapter
from allauth.socialaccount.models import SocialAccount, SocialApp
from allauth.socialaccount.providers.base import AuthProcess
from django.conf import settings
from django.contrib.auth import get_user_model, login, logout
from django.core.exceptions import ImproperlyConfigured
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.middleware.csrf import get_token
from django.views.csrf import csrf_failure as django_csrf_failure
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST
from rest_framework import mixins, status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import (
    CookieJWTAuthentication,
    clear_auth_cookie,
    set_auth_cookie,
)
from apps.accounts.models import ShippingAddress
from apps.accounts.permissions import IsAdmin
from apps.accounts.serializers import (
    LoginSerializer,
    ProfileUpdateSerializer,
    RegisterSerializer,
    ShippingAddressSerializer,
    UserAdminUpdateSerializer,
    UserListQuerySerializer,
    UserSerializer,
)
from apps.accounts.services import (
    authenticate_user,
    filter_users_by_role,
    register_user,
    safe_next_path,
    save_shipping_address,
    unlink_social_account,
    update_profile,
    update_user_by_admin,
)
from apps.accounts.social import (
    CONNECT_REDIRECT,
    CONNECT_SESSION_FLAG,
    CONNECT_SESSION_SECONDS,
    frontend_error_response,
)
from apps.core.exceptions import AppError

User = get_user_model()


@require_GET
@ensure_csrf_cookie  # sets the csrftoken cookie on the response
def csrf(request: HttpRequest) -> JsonResponse:
    """A CSRF token for the "log in with ..." forms.

    The forms POST straight to this API (the OAuth flow runs here), so the frontend needs a
    token first. It is not a secret: it is only useful together with the cookie set here."""
    return JsonResponse({"csrfToken": get_token(request)})


@require_GET
def social_complete(request: HttpRequest) -> HttpResponse:
    """The end of the social login (etap 12): allauth has just logged the user into a short
    Django session; here it is exchanged for our JWT cookie and the session is destroyed.

    This is the one place that bridges the two worlds, so it stays small. If the app ever moves
    to Django sessions for everything, this view and `apps.accounts.social` are what goes."""
    user = request.user
    if not user.is_authenticated:
        return frontend_error_response("SOCIAL_FAILED")  # opened by hand, no login behind it
    if not user.is_active:  # the auth backend already hides such users; this is a second check
        logout(request)
        return frontend_error_response("SOCIAL_ACCOUNT_BLOCKED")
    # The target is always the frontend: the host comes from settings, never from the request
    response = HttpResponseRedirect(settings.FRONTEND_URL + safe_next_path(request.GET.get("next")))
    set_auth_cookie(response, user)
    logout(request)  # from here on only the JWT identifies the user
    return response


def csrf_failure(request: HttpRequest, reason: str = "") -> HttpResponse:
    """The portal forms (log in and connect) come from the frontend, and their token goes stale
    when another tab logs in. Send those back with a message; Django's page for the rest."""
    if request.path.startswith("/accounts/"):
        return frontend_error_response("SOCIAL_FAILED")
    if request.path.startswith("/auth/social/"):
        return frontend_error_response("SOCIAL_FAILED", "/account")
    return django_csrf_failure(request, reason=reason)


@require_POST
def social_connect(request: HttpRequest, provider: str) -> HttpResponse:
    """Starts connecting a portal account to the logged-in user.

    allauth connects to the user of the SESSION, while we identify users by the JWT cookie. So a
    short session is opened here, marked with CONNECT_SESSION_FLAG, and ended by social_complete
    (or by the adapter when the connection fails). CSRF is enforced by the middleware, because
    this is a plain Django view (not DRF) and the form posts from the frontend."""
    authenticated = CookieJWTAuthentication().authenticate(request)
    if authenticated is None:
        # A form post replaces the whole page: send the browser to log in, not a JSON error
        return HttpResponseRedirect(f"{settings.FRONTEND_URL}/login?next=/account")
    try:
        portal = get_socialaccount_adapter().get_provider(request, provider)
    except (SocialApp.DoesNotExist, ImproperlyConfigured):
        return JsonResponse({"code": "NOT_FOUND"}, status=404)  # not a portal we offer
    login(request, authenticated[0])
    request.session[CONNECT_SESSION_FLAG] = True
    request.session.set_expiry(CONNECT_SESSION_SECONDS)
    try:
        return portal.redirect(request, AuthProcess.CONNECT, next_url=CONNECT_REDIRECT)
    except Exception:
        logout(request)  # never leave a logged-in session behind
        raise


class SocialAccountsView(APIView):
    """GET: which portals the user has connected (and whether there is a password as well)."""

    def get(self, request: Request) -> Response:
        providers = SocialAccount.objects.filter(user=request.user).values_list(
            "provider", flat=True
        )
        return Response(
            {
                "providers": sorted(set(providers)),
                "has_password": request.user.has_usable_password(),
            }
        )


class SocialAccountDetailView(APIView):
    """DELETE: disconnects one portal (refused when it is the last way to log in)."""

    def delete(self, request: Request, provider: str) -> Response:
        if provider not in settings.SOCIALACCOUNT_PROVIDERS:
            raise Http404
        unlink_social_account(request.user, provider)
        return Response(status=status.HTTP_204_NO_CONTENT)


class RegisterView(APIView):
    # No authentication classes: otherwise an expired cookie would block registration (401)
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = register_user(**serializer.validated_data)
        response = Response(UserSerializer(user).data, status=status.HTTP_201_CREATED)
        set_auth_cookie(response, user)
        return response


class LoginView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate_user(**serializer.validated_data)
        response = Response(UserSerializer(user).data)
        set_auth_cookie(response, user)
        return response


class LogoutView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request: Request) -> Response:
        response = Response(status=status.HTTP_204_NO_CONTENT)
        clear_auth_cookie(response)
        logout(request)  # also ends a session left over from an abandoned social connection
        return response


class MeView(APIView):
    """The current user (default authentication and IsAuthenticated apply)."""

    def get(self, request: Request) -> Response:
        return Response(UserSerializer(request.user).data)

    def patch(self, request: Request) -> Response:
        serializer = ProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = update_profile(request.user, **serializer.validated_data)
        return Response(UserSerializer(user).data)


class MyAddressView(APIView):
    def get(self, request: Request) -> Response:
        address = ShippingAddress.objects.filter(user=request.user).first()
        if address is None:
            # DRF renders Response(None) as an empty body; the contract says JSON null
            return JsonResponse(None, safe=False)
        return Response(ShippingAddressSerializer(address).data)

    def put(self, request: Request) -> Response:
        serializer = ShippingAddressSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        address = save_shipping_address(request.user, **serializer.validated_data)
        return Response(ShippingAddressSerializer(address).data)


class UserAdminViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    """GET /users (list) and PATCH /users/{id} (role and block). Administrators only."""

    permission_classes = [IsAdmin]
    serializer_class = UserSerializer

    def get_queryset(self):
        # prefetch_related: one extra query for the groups of the whole page
        queryset = User.objects.prefetch_related("groups").order_by("id")
        if self.action != "list":
            return queryset

        params = UserListQuerySerializer(data=self.request.query_params)
        params.is_valid(raise_exception=True)
        if role := params.validated_data.get("role"):
            queryset = filter_users_by_role(queryset, role)
        if search := params.validated_data.get("search"):
            queryset = queryset.filter(email__icontains=search)
        return queryset

    def get_object(self):
        try:
            return super().get_object()
        except Http404:
            raise AppError("USER_NOT_FOUND", 404) from None

    def partial_update(self, request: Request, *args, **kwargs) -> Response:
        target = self.get_object()
        serializer = UserAdminUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = update_user_by_admin(request.user, target, **serializer.validated_data)
        return Response(UserSerializer(user).data)
