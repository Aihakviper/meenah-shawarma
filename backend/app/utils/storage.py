from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile, status

from app.core.config import settings

ALLOWED_RECEIPT_MIME_TYPES: dict[str, str] = {
    "image/jpeg": ".jpg",
    "image/png": ".png",
    "image/webp": ".webp",
    "application/pdf": ".pdf",
}
MAX_RECEIPT_SIZE_BYTES = 5 * 1024 * 1024  # 5 MB


async def save_receipt_file(order_code: str, upload: UploadFile) -> str:
    content_type = (upload.content_type or "").lower()
    if content_type not in ALLOWED_RECEIPT_MIME_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported receipt file type. Allowed: JPEG, PNG, WebP, or PDF.",
        )

    data = await upload.read()
    if not data:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded receipt file is empty.",
        )
    if len(data) > MAX_RECEIPT_SIZE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail="Receipt file exceeds the 5MB maximum size.",
        )

    ext = ALLOWED_RECEIPT_MIME_TYPES[content_type]
    safe_name = f"{order_code}_{uuid4().hex[:10]}{ext}"

    if settings.STORAGE_BACKEND == "local":
        base_dir = Path(settings.LOCAL_UPLOAD_DIR).resolve() / "receipts"
        base_dir.mkdir(parents=True, exist_ok=True)
        dest = base_dir / safe_name
        dest.write_bytes(data)
        return f"/uploads/receipts/{safe_name}"

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Storage backend '{settings.STORAGE_BACKEND}' is not configured yet.",
    )
