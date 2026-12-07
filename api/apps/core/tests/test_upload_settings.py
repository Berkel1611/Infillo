"""Settings the file upload depends on. APIClient ignores CORS, so without this test a missing
header would show up only in the browser."""

from rest_framework.test import APIClient


def test_preflight_allows_upload_header():
    response = APIClient().options(
        "/products/1/images",
        HTTP_ORIGIN="http://localhost:3000",
        HTTP_ACCESS_CONTROL_REQUEST_METHOD="POST",
        HTTP_ACCESS_CONTROL_REQUEST_HEADERS="x-infillo-upload",
    )

    assert "x-infillo-upload" in response["access-control-allow-headers"]
