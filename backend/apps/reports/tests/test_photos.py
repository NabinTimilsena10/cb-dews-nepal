"""Photo checks and cleaning (photos.py): metadata removed, only real JPEG/PNG/WebP, size limits.
All photos are generated SIMULATED pictures (apps/reports/demo.py)."""
import io

import pytest
from PIL import Image

from apps.reports import photos
from apps.reports.demo import FAKE_COMMENT, FAKE_MAKE, demo_photo, has_gps

from .conftest import upload


def open_jpeg(data):
    image = Image.open(io.BytesIO(data))
    assert image.format == "JPEG"
    return image


def test_the_test_photo_really_has_gps_exif():
    """Guard for the tests below: the input does carry GPS, make and comment."""
    data = demo_photo()
    assert has_gps(data)
    assert FAKE_MAKE.encode() in data and FAKE_COMMENT.encode() in data


@pytest.mark.parametrize("fmt", ["JPEG", "PNG", "WEBP"])
def test_all_metadata_is_removed(fmt):
    cleaned = photos.clean_photo(upload(demo_photo(fmt)))
    for data in (cleaned.image, cleaned.thumbnail):
        image = open_jpeg(data)
        assert len(image.getexif()) == 0  # no EXIF tags at all...
        assert not has_gps(data)  # ...so certainly no GPS position
        assert "exif" not in image.info and "icc_profile" not in image.info and "comment" not in image.info
        assert b"Exif" not in data  # not even the EXIF header in the raw bytes
        assert FAKE_MAKE.encode() not in data and FAKE_COMMENT.encode() not in data


def test_photo_is_turned_upright_before_the_orientation_tag_is_dropped():
    # 640x480 stored sideways with orientation 6: shown upright it is 480 wide and 640 high.
    cleaned = photos.clean_photo(upload(demo_photo(orientation=6)))
    assert (cleaned.width, cleaned.height) == (480, 640)


def test_large_photo_is_shrunk_and_a_thumbnail_is_made():
    cleaned = photos.clean_photo(upload(demo_photo(size=(4000, 3000), with_exif=False)))
    assert (cleaned.width, cleaned.height) == (2560, 1920)
    thumb = open_jpeg(cleaned.thumbnail)
    assert max(thumb.size) == photos.THUMBNAIL_SIDE


def test_transparent_png_gets_a_white_background():
    image = Image.new("RGBA", (20, 20), (0, 0, 0, 0))
    buffer = io.BytesIO()
    image.save(buffer, "PNG")
    cleaned = photos.clean_photo(upload(buffer.getvalue(), "x.png", "image/png"))
    assert open_jpeg(cleaned.image).getpixel((5, 5)) == pytest.approx((255, 255, 255), abs=2)


@pytest.mark.parametrize("data, name", [
    (b"%PDF-1.7 not a photo", "report.jpg"),               # a PDF renamed to .jpg
    (b"<svg xmlns='http://www.w3.org/2000/svg'/>", "a.png"),  # SVG (can carry scripts)
    (b"", "empty.jpg"),
    (demo_photo()[:500], "cut-off.jpg"),                   # broken / incomplete JPEG
])
def test_files_that_are_not_real_photos_are_refused(data, name):
    with pytest.raises(photos.PhotoError, match="not a valid JPEG, PNG or WebP"):
        photos.clean_photo(upload(data, name))


def test_gif_is_refused_even_though_it_is_a_real_image():
    buffer = io.BytesIO()
    Image.new("RGB", (10, 10)).save(buffer, "GIF")
    with pytest.raises(photos.PhotoError, match="not a valid JPEG, PNG or WebP"):
        photos.clean_photo(upload(buffer.getvalue(), "photo.jpg"))  # the name does not matter


def test_photo_over_5_mb_is_refused(monkeypatch):
    monkeypatch.setattr(photos, "MAX_BYTES", 1000)
    with pytest.raises(photos.PhotoError, match="larger than 5 MB"):
        photos.clean_photo(upload(demo_photo()))


def test_real_5_mb_limit():
    big = upload(b"\xff\xd8" + b"0" * (5 * 1024 * 1024))  # 5 MB + 2 bytes
    with pytest.raises(photos.PhotoError, match="larger than 5 MB"):
        photos.clean_photo(big)


def test_too_many_pixels_is_refused(monkeypatch):
    monkeypatch.setattr(photos, "MAX_PIXELS", 640 * 480 - 1)
    with pytest.raises(photos.PhotoError, match="too many pixels"):
        photos.clean_photo(upload(demo_photo()))
