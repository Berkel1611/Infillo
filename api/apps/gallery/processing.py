"""Turns an uploaded file into the two images we store. Pure: no database, no disk.

Nothing the client says about the file (name, Content-Type) is trusted. The content is decoded
and encoded again, so what we save is an image we made ourselves, without the original metadata
(a phone photo can carry the GPS position of the owner's home).
"""

from dataclasses import dataclass
from io import BytesIO
from typing import BinaryIO

from PIL import Image, ImageOps

from apps.core.exceptions import AppError

MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MAX_PIXELS = 40_000_000  # a small file can unpack to gigabytes of memory
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")
FULL_SIZE = 1600  # longer side, pixels
THUMBNAIL_SIZE = 480
WEBP_QUALITY = 85


@dataclass(frozen=True)
class ProcessedImage:
    full: bytes
    thumbnail: bytes
    width: int  # of `full`
    height: int


def process_upload(file: BinaryIO, size: int) -> ProcessedImage:
    """Raises AppError IMAGE_TOO_LARGE or UNSUPPORTED_IMAGE."""
    if size > MAX_UPLOAD_BYTES:
        raise AppError("IMAGE_TOO_LARGE")
    image = _decode(file)
    full, (width, height) = _encode(image, FULL_SIZE)
    thumbnail, _ = _encode(image, THUMBNAIL_SIZE)
    return ProcessedImage(full=full, thumbnail=thumbnail, width=width, height=height)


def _decode(file: BinaryIO) -> Image.Image:
    """The first frame of the picture, turned upright, in RGB or RGBA."""
    try:
        # `formats` limits which decoders may run at all
        with Image.open(file, formats=ALLOWED_FORMATS) as source:
            # open() reads only the header, so the size is known before the pixels are unpacked
            if source.width * source.height > MAX_PIXELS:
                raise AppError("IMAGE_TOO_LARGE")
            # Phones store the picture sideways plus an "orientation" tag; apply it, because
            # the tag is dropped with the rest of the metadata. This also loads the pixels.
            upright = ImageOps.exif_transpose(source)
            return upright.convert("RGBA" if upright.has_transparency_data else "RGB")
    except Image.DecompressionBombError:
        raise AppError("IMAGE_TOO_LARGE") from None
    except (OSError, SyntaxError, ValueError):
        # not an image, another format, or a damaged file (Pillow raises all three)
        raise AppError("UNSUPPORTED_IMAGE") from None


def _encode(image: Image.Image, max_side: int) -> tuple[bytes, tuple[int, int]]:
    copy = image.copy()
    copy.thumbnail((max_side, max_side))  # keeps the proportions and never enlarges
    buffer = BytesIO()
    # No exif / icc_profile / xmp arguments on purpose: the WebP writer stores only the metadata
    # passed here, so nothing from the source file travels to the output
    copy.save(buffer, "WEBP", quality=WEBP_QUALITY)
    return buffer.getvalue(), copy.size
