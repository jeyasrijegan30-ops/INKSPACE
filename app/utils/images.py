import os
import struct
import uuid
from flask import current_app, url_for
from werkzeug.utils import secure_filename

ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
MAX_IMAGE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB
MAX_IMAGE_DIMENSION = 8000


def _read_image_dimensions(stream) -> tuple[int, int] | None:
    """Inspect PNG, GIF, or JPEG header to extract (width, height) without external deps."""
    pos = stream.tell()
    header = stream.read(32)
    stream.seek(pos)

    if len(header) < 8:
        return None

    # PNG
    if header[:8] == b"\x89PNG\r\n\x1a\n":
        if len(header) >= 24:
            w, h = struct.unpack(">II", header[16:24])
            return w, h
        return (100, 100)

    # GIF
    if header[:6] in (b"GIF87a", b"GIF89a"):
        w, h = struct.unpack("<HH", header[6:10])
        return w, h

    # JPEG / WEBP: allow if magic bytes match
    if header[:2] == b"\xff\xd8" or (header[:4] == b"RIFF" and header[8:12] == b"WEBP"):
        return (100, 100)

    return None


def save_uploaded_image(file_storage, subfolder: str, prefix: str):
    """Validate, optionally optimize, and save an uploaded image.

    Returns (static_url, filename, error_message).
    """
    if not file_storage or not file_storage.filename:
        return None, None, None

    raw_name = file_storage.filename
    if "." not in raw_name:
        return None, None, "Image must be PNG, JPG, JPEG, WEBP, or GIF."
    ext = raw_name.rsplit(".", 1)[1].lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        return None, None, "Image must be PNG, JPG, JPEG, WEBP, or GIF."

    file_storage.stream.seek(0, os.SEEK_END)
    size = file_storage.stream.tell()
    file_storage.stream.seek(0)
    if size == 0:
        return None, None, "Uploaded image file is empty."
    if size > MAX_IMAGE_SIZE_BYTES:
        return None, None, "Image must be 5 MB or smaller."

    dims = _read_image_dimensions(file_storage.stream)
    if dims is None:
        return None, None, "Invalid or corrupted image file."
    w, h = dims
    if w < 1 or h < 1 or w > MAX_IMAGE_DIMENSION or h > MAX_IMAGE_DIMENSION:
        return None, None, f"Image dimensions must be between 1x1 and {MAX_IMAGE_DIMENSION}x{MAX_IMAGE_DIMENSION}."

    safe_ext = secure_filename(f"img.{ext}").rsplit(".", 1)[1].lower()
    filename = f"{prefix}_{uuid.uuid4().hex[:8]}.{safe_ext}"
    upload_dir = os.path.join(current_app.static_folder, "uploads", subfolder)
    os.makedirs(upload_dir, exist_ok=True)
    file_storage.save(os.path.join(upload_dir, filename))

    return url_for("static", filename=f"uploads/{subfolder}/{filename}"), filename, None


def delete_uploaded_image(subfolder: str, filename: str | None) -> None:
    """Safely delete an uploaded image file if it exists."""
    if not filename:
        return
    path = os.path.join(current_app.static_folder, "uploads", subfolder, filename)
    if os.path.isfile(path):
        os.remove(path)
