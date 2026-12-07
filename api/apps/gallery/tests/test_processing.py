"""process_upload: what a client may send and what we keep from it. No database."""

from io import BytesIO

import pytest
from PIL import Image

from apps.core.exceptions import AppError
from apps.gallery import processing
from apps.gallery.processing import MAX_UPLOAD_BYTES, process_upload
from apps.gallery.tests.images import make_image

ORIENTATION_TAG = 0x0112
MAKE_TAG = 0x010F
GPS_IFD_TAG = 0x8825


def run(data: bytes, size: int | None = None):
    return process_upload(BytesIO(data), len(data) if size is None else size)


def opened(blob: bytes) -> Image.Image:
    return Image.open(BytesIO(blob))


def refusal_code(data: bytes, size: int | None = None) -> str:
    with pytest.raises(AppError) as error:
        run(data, size)
    assert error.value.status_code == 400
    return error.value.error_code


def test_large_image_is_scaled_to_webp():
    result = run(make_image(size=(3200, 1600)))

    assert (result.width, result.height) == (1600, 800)
    assert opened(result.full).format == "WEBP"
    assert opened(result.full).size == (1600, 800)
    assert opened(result.thumbnail).format == "WEBP"
    assert opened(result.thumbnail).size == (480, 240)


def test_small_image_is_not_enlarged():
    result = run(make_image(size=(100, 50)))

    assert opened(result.full).size == (100, 50)
    assert opened(result.thumbnail).size == (100, 50)


def test_exif_orientation_is_applied():
    exif = Image.Exif()
    exif[ORIENTATION_TAG] = 6  # "rotate 90 degrees clockwise to view"

    result = run(make_image(size=(800, 400), exif=exif))

    assert (result.width, result.height) == (400, 800)


def test_metadata_is_removed():
    exif = Image.Exif()
    exif[MAKE_TAG] = "SecretPhone"
    exif[GPS_IFD_TAG] = {1: "N", 3: "E"}
    data = make_image(exif=exif)
    assert dict(opened(data).getexif())  # the input really carries metadata

    result = run(data)

    for blob in (result.full, result.thumbnail):
        assert dict(opened(blob).getexif()) == {}
        assert b"SecretPhone" not in blob


@pytest.mark.parametrize(("mode", "fmt"), [("RGBA", "PNG"), ("P", "PNG"), ("CMYK", "JPEG")])
def test_other_color_modes_are_accepted(mode, fmt):
    result = run(make_image(fmt, mode=mode))

    assert opened(result.full).format == "WEBP"


def test_transparency_is_kept():
    result = run(make_image("PNG", mode="RGBA"))  # a new RGBA image is fully transparent

    assert opened(result.full).mode == "RGBA"


@pytest.mark.parametrize(
    "data",
    [
        b"not an image",
        b"<html><script>alert(1)</script></html>",
        make_image("GIF"),
        make_image()[: len(make_image()) // 2],  # a valid header, then cut off
    ],
    ids=["text", "html", "gif", "truncated"],
)
def test_unsupported_content_is_refused(data):
    assert refusal_code(data) == "UNSUPPORTED_IMAGE"


def test_too_many_bytes_are_refused():
    assert refusal_code(make_image(), size=MAX_UPLOAD_BYTES + 1) == "IMAGE_TOO_LARGE"


def test_too_many_pixels_are_refused(monkeypatch):
    monkeypatch.setattr(processing, "MAX_PIXELS", 100)

    assert refusal_code(make_image(size=(20, 20))) == "IMAGE_TOO_LARGE"


def test_decompression_bomb_is_refused(monkeypatch):
    # Pillow's own guard fires while opening, before our check
    monkeypatch.setattr(Image, "MAX_IMAGE_PIXELS", 100)

    assert refusal_code(make_image(size=(40, 40))) == "IMAGE_TOO_LARGE"


def test_animation_keeps_the_first_frame():
    buffer = BytesIO()
    first = Image.new("RGB", (60, 40), "red")
    first.save(buffer, "WEBP", save_all=True, append_images=[Image.new("RGB", (60, 40), "blue")])
    assert opened(buffer.getvalue()).n_frames == 2

    result = run(buffer.getvalue())

    assert getattr(opened(result.full), "n_frames", 1) == 1
