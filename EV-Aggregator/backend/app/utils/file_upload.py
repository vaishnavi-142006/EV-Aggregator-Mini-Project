import os
import io
from PIL import Image
import uuid
from pathlib import Path
from typing import Set

from fastapi import UploadFile

from app.core.config import settings
from app.core.exceptions import AppException

ALLOWED_MIME_TYPES: Set[str] = {
    "image/jpeg",
    "image/png",
    "image/webp",
    "application/pdf",
}

ALLOWED_EXTENSIONS: Set[str] = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}


async def save_verified_upload(file: UploadFile, subfolder: str) -> tuple[str, str, int]:
    """Validate file extension, MIME type, and size, then store safely outside public web root."""
    filename = Path(file.filename or "document.bin").name
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise AppException(f"Unsupported file extension '{ext}'. Allowed: JPG, PNG, WEBP, PDF.")
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise AppException(f"Unsupported content type '{file.content_type}'.")

    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    content = await file.read(max_bytes + 1)
    signatures = {
        ".png": ("image/png", bytes.fromhex("89504e470d0a1a0a")),
        ".jpg": ("image/jpeg", bytes.fromhex("ffd8ff")),
        ".pdf": ("application/pdf", b"%PDF-"),
        ".webp": ("image/webp", b"RIFF"),
    }
    mime, magic = signatures[".jpg" if ext == ".jpeg" else ext]
    if (
        file.content_type != mime
        or not content.startswith(magic)
        or (ext == ".webp" and content[8:12] != b"WEBP")
    ):
        raise AppException("The file contents do not match the document type.")
    if len(content) == 0:
        raise AppException("Uploaded file is empty.")
    if len(content) > max_bytes:
        raise AppException(f"File size exceeds {settings.MAX_UPLOAD_MB} MB limit.")

    if len(filename) > 240:
        raise AppException("Shorten the file name before uploading.")
    if mime.startswith("image/"):
        try:
            with Image.open(io.BytesIO(content)) as image:
                if image.width * image.height > 24_000_000 or Image.MIME.get(image.format) != mime:
                    raise ValueError("Invalid dimensions or format")
                image.verify()
            with Image.open(io.BytesIO(content)) as image:
                image.load()
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
            raise AppException("Choose a readable charger or document image under 24 megapixels.") from exc
    elif not content.rstrip().endswith(b"%%EOF"):
        raise AppException("Choose a complete PDF document.")
    target_dir = Path(settings.UPLOAD_DIR) / subfolder
    target_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}{ext}"
    dest = target_dir / stored_name
    dest.write_bytes(content)
    return filename, stored_name, len(content)


def get_upload_path(subfolder: str, stored_filename: str) -> Path:
    """Resolve stored file path safely preventing path traversal."""
    base = (Path(settings.UPLOAD_DIR) / subfolder).resolve()
    target = (base / os.path.basename(stored_filename)).resolve()
    if base not in target.parents and target != base:
        raise AppException("Invalid file path", status_code=400)
    return target
