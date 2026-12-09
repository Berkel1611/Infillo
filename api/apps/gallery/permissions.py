from rest_framework.permissions import BasePermission
from rest_framework.request import Request

from apps.core.exceptions import AppError
from apps.gallery.processing import MAX_UPLOAD_BYTES

UPLOAD_HEADER = "X-Infillo-Upload"
# The description (10 000 characters, up to 4 bytes each) and the multipart framing
REQUEST_ALLOWANCE_BYTES = 256 * 1024
MAX_REQUEST_BYTES = MAX_UPLOAD_BYTES + REQUEST_ALLOWANCE_BYTES


class RequireUploadHeader(BasePermission):
    """CSRF guard of the upload. A page on another origin can send a multipart POST with a plain
    form, but it cannot add a header of its own without a CORS preflight, which we refuse.
    Checked with the other permissions, before the body is read.

    It also refuses a body that declares more than the file limit plus room for the other form
    parts. process_upload checks the file size too, but only after Django has received and
    spooled the whole body; this is the cheap early stop. A client that sends no length (chunked)
    is not stopped here: that limit belongs to the web server in front of the app."""

    def has_permission(self, request: Request, view) -> bool:
        if request.method != "POST":
            return True
        if not request.headers.get(UPLOAD_HEADER):
            raise AppError("UPLOAD_HEADER_REQUIRED", 403)
        declared = request.META.get("CONTENT_LENGTH", "")
        if declared.isdigit() and int(declared) > MAX_REQUEST_BYTES:
            raise AppError("IMAGE_TOO_LARGE")
        return True
