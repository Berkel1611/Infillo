from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from apps.accounts.models import (
    ROLE_ADMIN,
    ROLE_MODERATOR,
    ROLE_USER,
    ShippingAddress,
    username_validator,
)
from apps.themes.models import Theme

User = get_user_model()


class UserSerializer(serializers.ModelSerializer):
    """Output only. Never contains the password."""

    role = serializers.CharField(read_only=True)

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "username",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "date_joined",
            "theme_id",
        )
        read_only_fields = fields


class ProfileFieldsSerializer(serializers.Serializer):
    """Fields shared by registration and profile update (one set of rules for both)."""

    username = serializers.CharField(min_length=3, max_length=30, validators=[username_validator])
    # Optional: an empty name is allowed (it is required only when placing an order)
    first_name = serializers.CharField(max_length=50, required=False, allow_blank=True)
    last_name = serializers.CharField(max_length=80, required=False, allow_blank=True)


class RegisterSerializer(ProfileFieldsSerializer):
    """Input only. A plain Serializer on purpose: uniqueness
    is checked in services.py (-> 409)."""

    # Optional here (empty = a free name is generated); in the profile it stays required
    username = serializers.CharField(
        min_length=3,
        max_length=30,
        validators=[username_validator],
        required=False,
        allow_blank=True,
    )
    email = serializers.EmailField(max_length=254)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)

    def validate_email(self, value: str) -> str:
        return value.lower()

    def validate(self, attrs):
        candidate = User(
            email=attrs["email"],
            username=attrs.get("username", ""),
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        try:
            validate_password(attrs["password"], candidate)
        except DjangoValidationError as error:
            raise serializers.ValidationError(
                {
                    "password": [
                        serializers.ErrorDetail(item.messages[0], code=item.code)
                        for item in error.error_list
                    ]
                }
            ) from error
        return attrs


class LoginSerializer(serializers.Serializer):
    login = serializers.CharField(max_length=254)
    password = serializers.CharField(max_length=128, write_only=True, trim_whitespace=False)


class ProfileUpdateSerializer(ProfileFieldsSerializer):
    """PATCH /auth/me. Used with partial=True: only the fields that were sent are required."""

    # Sent as `theme_id`, validated into a Theme object under the key `theme` (source). An
    # unknown id gives a VALIDATION_ERROR on this field; null = back to the default theme
    theme_id = serializers.PrimaryKeyRelatedField(
        source="theme", queryset=Theme.objects.all(), allow_null=True, required=False
    )


class ShippingAddressSerializer(serializers.ModelSerializer):
    # Field rules come from the model
    class Meta:
        model = ShippingAddress
        fields = ("street", "postal_code", "city", "phone", "updated_at")
        read_only_fields = ("updated_at",)


class UserListQuerySerializer(serializers.Serializer):
    """Validates the query string of GET /users (?role=&search=)."""

    role = serializers.ChoiceField(
        choices=[ROLE_USER, ROLE_MODERATOR, ROLE_ADMIN], required=False, allow_blank=True
    )
    search = serializers.CharField(max_length=254, required=False, allow_blank=True)


class UserAdminUpdateSerializer(serializers.Serializer):
    """PATCH /users/{id}. The role "admin" is not accepted:
    administrators come from createsuperuser."""

    role = serializers.ChoiceField(choices=[ROLE_USER, ROLE_MODERATOR], required=False)
    is_active = serializers.BooleanField(required=False)
