"""SIMULATED demo photos for tests, e2e_check and simulate_report. Never real pictures.

The photo deliberately CARRIES EXIF metadata (a made-up GPS position, camera make and a
comment), the same kind of data a real phone adds, so the checks can prove that photos.py
removes all of it.
"""
import io

from PIL import ExifTags, Image, ImageDraw

FAKE_MAKE = "SIMULATED-CAMERA-MAKE"
FAKE_COMMENT = "SIMULATED-SECRET-COMMENT"


def demo_photo(fmt="JPEG", size=(640, 480), with_exif=True, orientation=None):
    """Bytes of a generated picture: a grey-blue background with "SIMULATED" written on it.

    with_exif: add a made-up GPS position (28.2096 N, 83.9856 E), camera make and comment.
    orientation: an EXIF orientation value, e.g. 6 = "turn 90° to show upright".
    """
    image = Image.new("RGB", size, (70, 110, 150))
    draw = ImageDraw.Draw(image)
    draw.rectangle([10, 10, size[0] - 10, size[1] - 10], outline=(255, 255, 255), width=4)
    draw.text((24, 24), "SIMULATED - demo photo, not real", fill=(255, 255, 255))

    exif = Image.Exif()
    if with_exif:
        exif[ExifTags.Base.Make] = FAKE_MAKE
        exif[ExifTags.Base.ImageDescription] = FAKE_COMMENT
        gps = exif.get_ifd(ExifTags.IFD.GPSInfo)
        gps[ExifTags.GPS.GPSLatitudeRef] = "N"
        gps[ExifTags.GPS.GPSLatitude] = (28.0, 12.0, 34.56)
        gps[ExifTags.GPS.GPSLongitudeRef] = "E"
        gps[ExifTags.GPS.GPSLongitude] = (83.0, 59.0, 8.16)
    if orientation:
        exif[ExifTags.Base.Orientation] = orientation

    buffer = io.BytesIO()
    options = {"exif": exif.tobytes()} if len(exif) or with_exif else {}
    image.save(buffer, fmt, **options)
    return buffer.getvalue()


def has_gps(data):
    """True if the image bytes carry an EXIF GPS block."""
    with Image.open(io.BytesIO(data)) as image:
        return bool(image.getexif().get_ifd(ExifTags.IFD.GPSInfo))
