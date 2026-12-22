"""Pure helpers of social login: username generation, provider name split, safe `next` path."""

import re
from unittest.mock import patch

import pytest
from django.contrib.auth import get_user_model

from apps.accounts.services import generate_username, safe_next_path, split_provider_name

User = get_user_model()

GENERATED = re.compile(r"^user\d{5,6}$")
USERNAME_RULE = re.compile(r"^[\w.+-]{3,30}\Z")


def make_user(username: str):
    return User.objects.create_user(email=f"{username}@test.pl", username=username, password=None)


# --- generate_username ---


@pytest.mark.django_db
def test_generate_username_uses_a_public_handle() -> None:
    assert generate_username("jan-k") == "jan-k"


@pytest.mark.django_db
@pytest.mark.parametrize("candidates", [(), (None,), ("",), ("😀", "ab"), ("a" * 31,)])
def test_generate_username_falls_back_to_a_generated_name(candidates) -> None:
    username = generate_username(*candidates)

    assert GENERATED.match(username)


@pytest.mark.django_db
def test_generate_username_skips_a_taken_handle_case_insensitively() -> None:
    make_user("Jan")

    username = generate_username("jan")

    assert username.lower() != "jan"
    assert GENERATED.match(username)


@pytest.mark.django_db
def test_generate_username_cleans_the_handle() -> None:
    # "@" and spaces are not allowed in a username; what is left is long enough to use
    username = generate_username("jan k@")

    assert username == "jank"
    assert USERNAME_RULE.match(username)


@pytest.mark.django_db
def test_generate_username_tries_again_when_the_random_name_is_taken() -> None:
    make_user("user10001")

    # randbelow(990000) + 10000: the first draw (1) gives the taken "user10001", the second is free
    with patch("apps.accounts.services.secrets.randbelow", side_effect=[1, 2]):
        username = generate_username()

    assert username == "user10002"


@pytest.mark.django_db
def test_generated_names_differ() -> None:
    assert generate_username() != generate_username()


@pytest.mark.django_db
def test_generated_name_never_contains_an_at_sign() -> None:
    # The e-mail and the real name are private; they must not be offered as candidates
    assert "@" not in generate_username()


# --- split_provider_name ---


@pytest.mark.parametrize(
    ("first", "last", "name", "expected"),
    [
        ("Anna", "Nowak", None, ("Anna", "Nowak")),
        ("Anna", "Nowak", "Ktoś Inny", ("Anna", "Nowak")),
        (None, None, "Jan Kowalski", ("Jan", "Kowalski")),
        (None, None, "Anna Maria Nowak", ("Anna", "Maria Nowak")),
        (None, None, "  Jan   Kowalski  ", ("Jan", "Kowalski")),
        (None, None, "janek3d", ("", "")),
        (None, None, "", ("", "")),
        (None, None, None, ("", "")),
        ("Jan", None, None, ("", "")),  # only one of the pair: "both or none"
        (None, "Kowalski", "Jan Kowalski", ("Jan", "Kowalski")),
    ],
)
def test_split_provider_name(first, last, name, expected) -> None:
    assert split_provider_name(first, last, name) == expected


def test_split_provider_name_respects_the_field_limits() -> None:
    first, last = split_provider_name(None, None, f"{'a' * 60} {'b' * 100}")

    assert (len(first), len(last)) == (50, 80)


# --- safe_next_path ---


@pytest.mark.parametrize("value", ["/", "/cart", "/products?page=2", "/orders/12"])
def test_safe_next_path_keeps_relative_paths(value: str) -> None:
    assert safe_next_path(value) == value


@pytest.mark.parametrize(
    "value",
    [
        None,
        "",
        "cart",
        "//evil.pl",
        "/\\evil.pl",
        "https://evil.pl",
        "javascript:alert(1)",
        "/%2F/evil.pl",
        "/%5Cevil.pl",
        "/login",
        "/register?next=/",
        "/cart\nSet-Cookie: x=1",
    ],
)
def test_safe_next_path_refuses_everything_else(value) -> None:
    assert safe_next_path(value) == "/"
