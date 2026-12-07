"""Builds small image files in memory, so the tests need no binary fixtures."""

from io import BytesIO

from PIL import Image


def make_image(fmt="JPEG", size=(800, 600), mode="RGB", **save_kwargs) -> bytes:
    buffer = BytesIO()
    Image.new(mode, size).save(buffer, fmt, **save_kwargs)
    return buffer.getvalue()
