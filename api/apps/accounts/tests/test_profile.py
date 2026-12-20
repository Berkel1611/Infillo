from unittest.mock import patch

import pytest
from django.db import IntegrityError
from rest_framework.test import APIClient

from apps.accounts.models import ShippingAddress, User
from apps.accounts.services import update_profile
from apps.core.exceptions import AppError
from apps.themes.models import Theme

ADDRESS = {
    "street": "Ul. Lipowa 1/2",
    "postal_code": "15-001",
    "city": "Białystok",
    "phone": "+48 600 100 200",
}


# --- profile: PATCH /auth/me ---


def test_patch_changes_only_given_fields(login, regular_user) -> None:
    response = login(regular_user).patch("/auth/me", {"first_name": "Janusz"}, format="json")

    assert response.status_code == 200
    body = response.json()
    assert body["first_name"] == "Janusz"
    assert body["last_name"] == "Kowalski"
    assert body["username"] == "regular"
    regular_user.refresh_from_db()
    assert regular_user.first_name == "Janusz"


def test_patch_changes_username_first_and_last_name(login, regular_user) -> None:
    payload = {"username": "new.name", "first_name": "Anna", "last_name": "Nowak"}

    response = login(regular_user).patch("/auth/me", payload, format="json")

    assert response.status_code == 200
    assert response.json()["username"] == "new.name"
    regular_user.refresh_from_db()
    assert (regular_user.username, regular_user.first_name, regular_user.last_name) == (
        "new.name",
        "Anna",
        "Nowak",
    )


def test_patch_allows_changing_the_case_of_own_username(login, regular_user) -> None:
    response = login(regular_user).patch("/auth/me", {"username": "REGULAR"}, format="json")

    assert response.status_code == 200
    assert response.json()["username"] == "REGULAR"


def test_patch_rejects_username_taken_by_someone_else(login, regular_user, moderator) -> None:
    response = login(regular_user).patch("/auth/me", {"username": "MODERATOR"}, format="json")

    assert response.status_code == 409
    assert response.json() == {"code": "USERNAME_TAKEN"}
    regular_user.refresh_from_db()
    assert regular_user.username == "regular"


@pytest.mark.parametrize(
    ("payload", "field", "error_type"),
    [
        ({"username": "ab"}, "username", "min_length"),
        ({"username": "bad@name"}, "username", "invalid_username"),
        ({"first_name": "x" * 51}, "first_name", "max_length"),
        ({"last_name": "x" * 81}, "last_name", "max_length"),
    ],
)
def test_patch_validates_fields(login, regular_user, payload, field, error_type) -> None:
    response = login(regular_user).patch("/auth/me", payload, format="json")

    assert response.status_code == 400
    assert {"field": field, "type": error_type} in response.json()["fields"]


def test_patch_one_name_keeps_the_pair_complete(login, regular_user) -> None:
    """Changing only the last name is fine: the first name from the account completes the pair."""
    response = login(regular_user).patch("/auth/me", {"last_name": "Nowak"}, format="json")

    assert response.status_code == 200
    assert response.json()["first_name"] == "Jan"
    assert response.json()["last_name"] == "Nowak"


@pytest.mark.parametrize(
    ("payload", "missing"),
    [({"first_name": ""}, "first_name"), ({"last_name": ""}, "last_name")],
)
def test_patch_cannot_clear_only_one_name(login, regular_user, payload, missing) -> None:
    response = login(regular_user).patch("/auth/me", payload, format="json")

    assert response.status_code == 400
    assert {"field": missing, "type": "required"} in response.json()["fields"]
    regular_user.refresh_from_db()
    assert (regular_user.first_name, regular_user.last_name) == ("Jan", "Kowalski")


def test_patch_cannot_fill_only_one_name_of_an_account_without_names(login, regular_user) -> None:
    User.objects.filter(pk=regular_user.pk).update(first_name="", last_name="")

    response = login(regular_user).patch("/auth/me", {"first_name": "Jan"}, format="json")

    assert response.status_code == 400
    assert {"field": "last_name", "type": "required"} in response.json()["fields"]


def test_patch_username_cannot_be_blank(login, regular_user) -> None:
    """Optional only at registration; in the profile the name stays (a free one was generated)."""
    response = login(regular_user).patch("/auth/me", {"username": ""}, format="json")

    assert response.status_code == 400
    assert {"field": "username", "type": "blank"} in response.json()["fields"]


def test_patch_names_can_be_cleared(login, regular_user) -> None:
    """First and last name are optional (etap 12): a blank value is saved, not refused."""
    response = login(regular_user).patch(
        "/auth/me", {"first_name": "", "last_name": ""}, format="json"
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == ""
    assert response.json()["last_name"] == ""
    regular_user.refresh_from_db()
    assert regular_user.first_name == ""
    assert regular_user.last_name == ""


def test_patch_cannot_change_email_role_or_flags(login, regular_user) -> None:
    payload = {"email": "hacker@test.pl", "role": "admin", "is_superuser": True, "is_staff": True}

    response = login(regular_user).patch("/auth/me", payload, format="json")

    assert response.status_code == 200
    regular_user.refresh_from_db()
    assert regular_user.email == "user@test.pl"
    assert regular_user.role == "user"
    assert not regular_user.is_superuser
    assert not regular_user.is_staff


def test_patch_with_empty_body_changes_nothing(login, regular_user) -> None:
    response = login(regular_user).patch("/auth/me", {}, format="json")

    assert response.status_code == 200
    assert response.json()["username"] == "regular"


def test_patch_requires_login_and_put_is_not_allowed(login, regular_user) -> None:
    assert APIClient().patch("/auth/me", {}, format="json").status_code == 401
    assert login(regular_user).put("/auth/me", {}, format="json").status_code == 405


# --- address: GET / PUT /auth/me/address ---


def test_address_is_null_until_saved(login, regular_user) -> None:
    response = login(regular_user).get("/auth/me/address")

    assert response.status_code == 200
    assert response.json() is None


def test_put_creates_then_overwrites_the_single_address(login, regular_user) -> None:
    client = login(regular_user)

    created = client.put("/auth/me/address", ADDRESS, format="json")
    assert created.status_code == 200
    body = created.json()
    assert {key: body[key] for key in ADDRESS} == ADDRESS
    assert "updated_at" in body

    changed = client.put("/auth/me/address", {**ADDRESS, "city": "Warszawa"}, format="json")
    assert changed.status_code == 200
    assert ShippingAddress.objects.filter(user=regular_user).count() == 1
    assert client.get("/auth/me/address").json()["city"] == "Warszawa"


def test_phone_is_optional(login, regular_user) -> None:
    payload = {key: value for key, value in ADDRESS.items() if key != "phone"}

    response = login(regular_user).put("/auth/me/address", payload, format="json")

    assert response.status_code == 200
    assert response.json()["phone"] == ""


@pytest.mark.parametrize(
    ("field", "value", "error_type"),
    [
        ("postal_code", "15001", "invalid_postal_code"),
        ("postal_code", "15-0011", "max_length"),
        ("postal_code", "ab-cde", "invalid_postal_code"),
        ("phone", "abc", "invalid_phone"),
        ("street", "", "blank"),
        ("city", "x" * 101, "max_length"),
    ],
)
def test_put_validates_fields(login, regular_user, field, value, error_type) -> None:
    response = login(regular_user).put("/auth/me/address", {**ADDRESS, field: value}, format="json")

    assert response.status_code == 400
    assert response.json()["code"] == "VALIDATION_ERROR"
    assert {"field": field, "type": error_type} in response.json()["fields"]
    assert not ShippingAddress.objects.exists()


def test_put_requires_street_postal_code_and_city(login, regular_user) -> None:
    response = login(regular_user).put("/auth/me/address", {}, format="json")

    assert response.status_code == 400
    required = {(item["field"], item["type"]) for item in response.json()["fields"]}
    assert required == {("street", "required"), ("postal_code", "required"), ("city", "required")}


def test_users_see_only_their_own_address(login, regular_user, moderator) -> None:
    login(regular_user).put("/auth/me/address", ADDRESS, format="json")

    assert login(moderator).get("/auth/me/address").json() is None
    assert login(regular_user).get("/auth/me/address").json()["street"] == ADDRESS["street"]


@pytest.mark.parametrize("method", ["get", "put"])
def test_address_requires_login(method: str) -> None:
    response = getattr(APIClient(), method)("/auth/me/address", ADDRESS, format="json")

    assert response.status_code == 401
    assert response.json() == {"code": "NOT_AUTHENTICATED"}


@pytest.mark.django_db
def test_address_is_deleted_together_with_the_user(regular_user) -> None:
    ShippingAddress.objects.create(
        user=regular_user, street="Lipowa 1", postal_code="15-001", city="Białystok"
    )

    regular_user.delete()

    assert not ShippingAddress.objects.exists()


# --- theme choice: PATCH /auth/me with theme_id ---


def make_theme(name: str = "Morski"):
    return Theme.objects.create(name=name, primary="#112233", secondary="#445566", accent="#778899")


def test_me_has_null_theme_id_by_default(login, regular_user) -> None:
    response = login(regular_user).get("/auth/me")

    assert response.status_code == 200
    assert response.json()["theme_id"] is None


def test_patch_theme_id_sets_theme(login, regular_user) -> None:
    theme = make_theme()

    response = login(regular_user).patch("/auth/me", {"theme_id": theme.id}, format="json")

    assert response.status_code == 200
    assert response.json()["theme_id"] == theme.id
    regular_user.refresh_from_db()
    assert regular_user.theme_id == theme.id


def test_patch_theme_id_null_clears_choice(login, regular_user) -> None:
    regular_user.theme = make_theme()
    regular_user.save()

    response = login(regular_user).patch("/auth/me", {"theme_id": None}, format="json")

    assert response.status_code == 200
    assert response.json()["theme_id"] is None
    regular_user.refresh_from_db()
    assert regular_user.theme_id is None


def test_patch_unknown_theme_id_is_400(login, regular_user) -> None:
    response = login(regular_user).patch("/auth/me", {"theme_id": 999999}, format="json")

    assert response.status_code == 400
    body = response.json()
    assert body["code"] == "VALIDATION_ERROR"
    assert [error["field"] for error in body["fields"]] == ["theme_id"]


def test_patch_without_theme_id_keeps_choice(login, regular_user) -> None:
    theme = make_theme()
    regular_user.theme = theme
    regular_user.save()

    response = login(regular_user).patch("/auth/me", {"first_name": "Janusz"}, format="json")

    assert response.status_code == 200
    assert response.json()["theme_id"] == theme.id


def test_deleting_chosen_theme_resets_users(regular_user) -> None:
    # Review Focus 1: SET_NULL, so the user simply falls back to the default theme
    theme = make_theme()
    regular_user.theme = theme
    regular_user.save()

    theme.delete()

    regular_user.refresh_from_db()
    assert regular_user.theme_id is None


def test_theme_choice_is_per_user(login, regular_user, moderator) -> None:
    theme = make_theme()

    login(regular_user).patch("/auth/me", {"theme_id": theme.id}, format="json")

    moderator.refresh_from_db()
    assert moderator.theme_id is None


def test_theme_deleted_before_save_is_theme_not_found_not_username_taken(regular_user) -> None:
    # The serializer found the theme, then an administrator deleted it before the UPDATE, so the
    # FK check fails. The FK is deferred (checked at commit), so the failure is simulated here.
    gone = Theme(pk=999999)

    with patch.object(User, "save", side_effect=IntegrityError):
        with pytest.raises(AppError) as raised:
            update_profile(regular_user, theme=gone)

    assert raised.value.error_code == "THEME_NOT_FOUND"


def test_integrity_error_with_an_existing_theme_is_still_username_taken(regular_user) -> None:
    theme = make_theme()

    with patch.object(User, "save", side_effect=IntegrityError):
        with pytest.raises(AppError) as raised:
            update_profile(regular_user, theme=theme)

    assert raised.value.error_code == "USERNAME_TAKEN"
