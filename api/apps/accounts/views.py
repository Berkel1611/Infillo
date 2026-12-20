from django.conf import settings
from django.contrib.auth import get_user_model, logout
from django.http import Http404, HttpRequest, HttpResponse, HttpResponseRedirect, JsonResponse
from django.middleware.csrf import get_token
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET
from rest_framework import mixins, status, viewsets
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.authentication import clear_auth_cookie, set_auth_cookie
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
    update_profile,
    update_user_by_admin,
)
from apps.accounts.social import frontend_error_response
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
