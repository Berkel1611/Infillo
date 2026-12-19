import pytest
from rest_framework.test import APIClient

from apps.themes.models import MAX_THEMES, Theme

pytestmark = pytest.mark.django_db

COLORS = {"primary": "#112233", "secondary": "#445566", "accent": "#778899"}
BAD_COLORS = ["red", "#fff", "ff0000", "#gggggg", "#ff0000;}", "url(x)", " #ff0000", ""]


def make_theme(name: str = "Morski") -> Theme:
    return Theme.objects.create(name=name, **COLORS)


def code(response) -> str:
    return response.json()["code"]


# --- permissions: guest 401, user 403, moderator 403, administrator allowed ---


def requests_for(theme: Theme):
    """(method, url, body) of every write endpoint."""
    return [
        ("post", "/themes", {"name": "Nowy", **COLORS}),
        ("patch", f"/themes/{theme.id}", {"name": "Zmieniony"}),
        ("post", f"/themes/{theme.id}/make-default", None),
        ("delete", f"/themes/{theme.id}", None),
    ]


@pytest.mark.parametrize("index", range(4))
def test_guest_gets_401(client, index):
    method, url, body = requests_for(make_theme())[index]

    response = getattr(client, method)(url, body, format="json")

    assert response.status_code == 401


@pytest.mark.parametrize("index", range(4))
@pytest.mark.parametrize("who", ["regular_user", "moderator"])
def test_non_admin_gets_403(login, request, who, index):
    method, url, body = requests_for(make_theme())[index]

    response = getattr(login(request.getfixturevalue(who)), method)(url, body, format="json")

    assert response.status_code == 403
    assert code(response) == "FORBIDDEN"
    assert Theme.objects.count() == 2  # nothing was created, changed or removed
    assert Theme.objects.get(name="Morski").is_default is False


@pytest.fixture
def client():
    return APIClient()


@pytest.fixture
def admin_client(login, administrator):
    return login(administrator)


# --- POST /themes ---


def test_create_returns_201_and_the_theme(admin_client):
    response = admin_client.post("/themes", {"name": "Morski", **COLORS}, format="json")

    assert response.status_code == 201
    body = response.json()
    assert body["name"] == "Morski"
    assert body["is_default"] is False
    assert body["primary"] == "#112233"
    assert Theme.objects.filter(name="Morski").exists()


def test_create_normalizes_uppercase_color(admin_client):
    payload = {"name": "Duzy", "primary": "#EF6C22", "secondary": "#AbCdEf", "accent": "#778899"}

    response = admin_client.post("/themes", payload, format="json")

    assert response.status_code == 201
    theme = Theme.objects.get(name="Duzy")
    assert (theme.primary, theme.secondary) == ("#ef6c22", "#abcdef")


@pytest.mark.parametrize("field", ["primary", "secondary", "accent"])
@pytest.mark.parametrize("bad", BAD_COLORS)
def test_invalid_colors_are_400(admin_client, field, bad):
    # Review Focus 5: nothing that could change a stylesheet gets stored
    response = admin_client.post("/themes", {"name": "Zly", **COLORS, field: bad}, format="json")

    assert response.status_code == 400
    assert code(response) == "VALIDATION_ERROR"
    assert field in [error["field"] for error in response.json()["fields"]]
    assert not Theme.objects.filter(name="Zly").exists()


def test_create_requires_every_field(admin_client):
    response = admin_client.post("/themes", {}, format="json")

    assert response.status_code == 400
    fields = {error["field"] for error in response.json()["fields"]}
    assert fields == {"name", "primary", "secondary", "accent"}


@pytest.mark.parametrize("name", ["A", "x" * 41, "   "])
def test_invalid_name_is_400(admin_client, name):
    response = admin_client.post("/themes", {"name": name, **COLORS}, format="json")

    assert response.status_code == 400
    assert "name" in [error["field"] for error in response.json()["fields"]]


def test_create_trims_the_name(admin_client):
    response = admin_client.post("/themes", {"name": "  Morski  ", **COLORS}, format="json")

    assert response.status_code == 201
    assert response.json()["name"] == "Morski"


def test_create_cannot_set_is_default(admin_client):
    response = admin_client.post(
        "/themes", {"name": "Spryciarz", "is_default": True, **COLORS}, format="json"
    )

    assert response.status_code == 201
    assert response.json()["is_default"] is False
    assert Theme.objects.filter(is_default=True).count() == 1


def test_duplicate_name_ignoring_case_is_409(admin_client):
    make_theme("Morski")

    response = admin_client.post("/themes", {"name": "MORSKI", **COLORS}, format="json")

    assert response.status_code == 409
    assert code(response) == "THEME_NAME_TAKEN"


def test_theme_limit_is_409(admin_client):
    Theme.objects.bulk_create(
        Theme(name=f"Motyw {number}", **COLORS) for number in range(MAX_THEMES - 1)
    )
    assert Theme.objects.count() == MAX_THEMES  # the default theme plus 49

    response = admin_client.post("/themes", {"name": "Ostatni", **COLORS}, format="json")

    assert response.status_code == 409
    assert code(response) == "THEME_LIMIT"
    assert Theme.objects.count() == MAX_THEMES


# --- PATCH /themes/{id} ---


def test_patch_changes_only_given_fields(admin_client):
    theme = make_theme()

    response = admin_client.patch(f"/themes/{theme.id}", {"accent": "#ABCDEF"}, format="json")

    assert response.status_code == 200
    theme.refresh_from_db()
    assert (theme.name, theme.primary, theme.accent) == ("Morski", "#112233", "#abcdef")


def test_patch_default_theme_changes_its_colors(admin_client, login, regular_user):
    # The "three base colors from the admin profile" bonus is just editing the default theme
    default = Theme.objects.get(is_default=True)

    response = admin_client.patch(
        f"/themes/{default.id}",
        {"primary": "#000001", "secondary": "#000002", "accent": "#000003"},
        format="json",
    )

    assert response.status_code == 200
    seen_by_user = login(regular_user).get("/theme").json()
    assert (seen_by_user["primary"], seen_by_user["secondary"], seen_by_user["accent"]) == (
        "#000001",
        "#000002",
        "#000003",
    )


def test_patch_ignores_is_default(admin_client):
    theme = make_theme()

    response = admin_client.patch(f"/themes/{theme.id}", {"is_default": True}, format="json")

    assert response.status_code == 200
    assert response.json()["is_default"] is False


def test_patch_keeping_own_name_in_other_case_is_allowed(admin_client):
    theme = make_theme("Morski")

    response = admin_client.patch(f"/themes/{theme.id}", {"name": "MORSKI"}, format="json")

    assert response.status_code == 200
    assert response.json()["name"] == "MORSKI"


def test_patch_to_taken_name_is_409(admin_client):
    make_theme("Morski")
    other = make_theme("Leśny")

    response = admin_client.patch(f"/themes/{other.id}", {"name": "morski"}, format="json")

    assert response.status_code == 409
    assert code(response) == "THEME_NAME_TAKEN"


def test_patch_invalid_color_is_400_and_changes_nothing(admin_client):
    theme = make_theme()

    response = admin_client.patch(f"/themes/{theme.id}", {"primary": "red"}, format="json")

    assert response.status_code == 400
    theme.refresh_from_db()
    assert theme.primary == "#112233"


def test_patch_unknown_id_is_404(admin_client):
    response = admin_client.patch("/themes/999999", {"name": "Nic"}, format="json")

    assert response.status_code == 404
    assert code(response) == "THEME_NOT_FOUND"


# --- POST /themes/{id}/make-default ---


def test_make_default_via_api(admin_client):
    theme = make_theme()

    response = admin_client.post(f"/themes/{theme.id}/make-default")

    assert response.status_code == 200
    assert response.json()["is_default"] is True
    assert list(Theme.objects.filter(is_default=True)) == [theme]


def test_make_default_unknown_id_is_404(admin_client):
    response = admin_client.post("/themes/999999/make-default")

    assert response.status_code == 404
    assert code(response) == "THEME_NOT_FOUND"


# --- DELETE /themes/{id} ---


def test_delete_returns_204(admin_client):
    theme = make_theme()

    response = admin_client.delete(f"/themes/{theme.id}")

    assert response.status_code == 204
    assert not Theme.objects.filter(pk=theme.pk).exists()


def test_delete_default_is_409(admin_client):
    default = Theme.objects.get(is_default=True)

    response = admin_client.delete(f"/themes/{default.id}")

    assert response.status_code == 409
    assert code(response) == "THEME_IS_DEFAULT"
    assert Theme.objects.filter(pk=default.pk).exists()


def test_delete_chosen_theme_resets_users_to_default(admin_client, login, regular_user):
    # Review Focus 1: users of a deleted theme fall back to the default, with no error
    theme = make_theme()
    regular_user.theme = theme
    regular_user.save()

    assert admin_client.delete(f"/themes/{theme.id}").status_code == 204

    response = login(regular_user).get("/theme")
    assert response.status_code == 200
    assert response.json()["is_default"] is True


def test_delete_unknown_id_is_404(admin_client):
    response = admin_client.delete("/themes/999999")

    assert response.status_code == 404
    assert code(response) == "THEME_NOT_FOUND"
