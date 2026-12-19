from datetime import timedelta

import pytest
from django.conf import settings
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken

from apps.themes.models import Theme

pytestmark = pytest.mark.django_db

PUBLIC_FIELDS = {"id", "name", "primary", "secondary", "accent", "is_default"}


def make_theme(name: str = "Morski") -> Theme:
    return Theme.objects.create(name=name, primary="#112233", secondary="#445566", accent="#778899")


# --- GET /theme ---


def test_guest_gets_default_theme():
    response = APIClient().get("/theme")

    assert response.status_code == 200
    body = response.json()
    assert body["is_default"] is True
    assert body["primary"] == "#ef6c22"


def test_user_without_choice_gets_default(login, regular_user):
    response = login(regular_user).get("/theme")

    assert response.status_code == 200
    assert response.json()["is_default"] is True


def test_user_with_choice_gets_chosen_theme(login, regular_user):
    theme = make_theme()
    regular_user.theme = theme
    regular_user.save()

    response = login(regular_user).get("/theme")

    assert response.status_code == 200
    body = response.json()
    assert body["id"] == theme.id
    assert body["is_default"] is False
    assert body["secondary"] == "#445566"


def test_expired_cookie_still_200_default(regular_user):
    # Review Focus 3: a stale cookie must not turn the stylesheet request into a 401
    expired = AccessToken.for_user(regular_user)
    expired.set_exp(lifetime=-timedelta(minutes=1))
    client = APIClient()
    client.cookies[settings.AUTH_COOKIE_NAME] = str(expired)

    response = client.get("/theme")

    assert response.status_code == 200
    assert response.json()["is_default"] is True


def test_forged_cookie_still_200_default():
    client = APIClient()
    client.cookies[settings.AUTH_COOKIE_NAME] = "not-a-token"

    response = client.get("/theme")

    assert response.status_code == 200
    assert response.json()["is_default"] is True


def test_current_theme_uses_constant_queries(login, regular_user, django_assert_max_num_queries):
    regular_user.theme = make_theme()
    regular_user.save()
    client = login(regular_user)

    # The user itself, plus one query for the theme
    with django_assert_max_num_queries(3):
        assert client.get("/theme").status_code == 200


def test_response_has_only_public_fields():
    assert set(APIClient().get("/theme").json()) == PUBLIC_FIELDS


# --- GET /themes ---


def test_list_requires_login():
    response = APIClient().get("/themes")

    assert response.status_code == 401
    assert response.json()["code"] == "NOT_AUTHENTICATED"


def test_list_is_paginated_default_first(login, regular_user):
    make_theme("Zzz")
    make_theme("aaa")

    response = login(regular_user).get("/themes")

    assert response.status_code == 200
    body = response.json()
    assert body["count"] == 3
    names = [theme["name"] for theme in body["results"]]
    assert names == ["Infillo", "aaa", "Zzz"]  # default first, then by name ignoring case
    assert body["results"][0]["is_default"] is True
    assert set(body["results"][0]) == PUBLIC_FIELDS
