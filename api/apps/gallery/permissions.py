from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.core.exceptions import AppError

UPLOAD_HEADER = "X-Infillo-Upload"


class RequireUploadHeader(BasePermission):
    """CSRF guard of the upload. A page on another origin can send a multipart POST with a plain
    form, but it cannot add a header of its own without a CORS preflight, which we refuse.
    Checked with the other permissions, before the body is read."""

    def has_permission(self, request: Request, view) -> bool:
        if request.method == "POST" and not request.headers.get(UPLOAD_HEADER):
            raise AppError("UPLOAD_HEADER_REQUIRED", 403)
        return True
