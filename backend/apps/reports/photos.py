"""Checks and cleans an uploaded report photo BEFORE anything is saved.

1. Size: at most 5 MB.
2. Real type: Pillow reads the file's content (not its name or the Content-Type the phone
   sent) and accepts only JPEG, PNG or WebP. Anything else, or a broken file, is refused.
3. Size in pixels: at most 40 megapixels, so a tiny file that unpacks into a huge picture
   (a "decompression bomb") cannot use up the server's memory.
4. Clean copy: the pixels are copied into a NEW image, which has no metadata at all
   (no EXIF, so no GPS position, phone model or time; no comments or colour profile).
   The photo is first turned upright using the EXIF orientation, which is then dropped.
5. Re-encoded as JPEG (at most 2560 px on the long side) plus a 400 px thumbnail.

Every photo is stored as JPEG, so the files are predictable and safe to serve.
"""
import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

ALLOWED_FORMATS = ["JPEG", "PNG", "WEBP"]
MAX_BYTES = 5 * 1024 * 1024
MAX_PIXELS = 40_000_000
MAX_SIDE = 2560
THUMBNAIL_SIDE = 400
MAX_PHOTOS = 3
JPEG_QUALITY = 85


class PhotoError(Exception):
    """The photo is refused. The message says why, in plain words."""


@dataclass
class CleanPhoto:
    image: bytes  # JPEG, no metadata
    thumbnail: bytes  # JPEG, no metadata
    width: int
    height: int


def clean_photo(upload):
    """Check one uploaded file and return a CleanPhoto, or raise PhotoError."""
    name = getattr(upload, "name", "photo")
    if upload.size > MAX_BYTES:
        raise PhotoError(f"{name}: the photo is larger than 5 MB.")
    try:
        upload.seek(0)
        # formats=...: only these decoders are tried, so e.g. a GIF, SVG or PDF is refused
        # even when it is named photo.jpg.
        with Image.open(upload, formats=ALLOWED_FORMATS) as image:
            if image.width * image.height > MAX_PIXELS:
                raise PhotoError(f"{name}: the photo has too many pixels (at most 40 megapixels).")
            image.load()  # decodes the whole file: a broken or cut-off file fails here
            upright = ImageOps.exif_transpose(image)
            pixels = _flatten(upright)
    except PhotoError:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError, SyntaxError, ValueError):
        raise PhotoError(f"{name}: not a valid JPEG, PNG or WebP photo.")

    # A brand-new image with only the pixels: nothing from the original file's metadata comes along.
    clean = Image.new("RGB", pixels.size)
    clean.paste(pixels)
    clean.thumbnail((MAX_SIDE, MAX_SIDE))  # only ever makes it smaller
    thumb = clean.copy()
    thumb.thumbnail((THUMBNAIL_SIDE, THUMBNAIL_SIDE))
    return CleanPhoto(image=_jpeg(clean), thumbnail=_jpeg(thumb), width=clean.width, height=clean.height)


def _flatten(image):
    """RGB pixels. A transparent PNG/WebP is put on a white background (JPEG has no transparency)."""
    if image.mode in ("RGBA", "LA") or (image.mode == "P" and "transparency" in image.info):
        rgba = image.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return image.convert("RGB")


def _jpeg(image):
    # No exif= or icc_profile= arguments, so the file gets no metadata.
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=JPEG_QUALITY, optimize=True)
    return buffer.getvalue()
