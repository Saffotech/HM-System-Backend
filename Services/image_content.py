"""Check profile-photo bytes, not only the filename extension."""
import io

from fastapi import HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

MAX_IMAGE_PIXELS = 20_000_000
_FORMATS = {".jpg": "JPEG", ".jpeg": "JPEG", ".png": "PNG", ".webp": "WEBP"}


def assert_image_matches_extension(file: UploadFile, extension: str) -> None:
    """Reject non-images, mismatched types, and oversized decoded images.

    The caller already enforced the extension allow-list and the byte-size limit.
    The file pointer is left at the start so the existing save path can copy it.
    """
    expected = _FORMATS.get(extension)
    if expected is None:
        raise HTTPException(status_code=400, detail="Only JPG, JPEG, PNG and WEBP images are allowed")
    file.file.seek(0)
    payload = file.file.read()
    file.file.seek(0)
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(payload)) as image:
            image.verify()
        with Image.open(io.BytesIO(payload)) as image:
            image.load()
            if image.width * image.height > MAX_IMAGE_PIXELS:
                raise HTTPException(status_code=400, detail="Image dimensions are too large")
            actual = (image.format or "").upper()
    except HTTPException:
        raise
    except (UnidentifiedImageError, Image.DecompressionBombError, OSError):
        raise HTTPException(status_code=400, detail="File content is not a valid image") from None
    if actual != expected:
        raise HTTPException(status_code=400, detail="File content does not match the image type")
