"""Pluggable object storage adapter supporting local disk (dev) and S3-compatible buckets (Cloudflare R2 / Supabase)."""

from pathlib import Path
from typing import Any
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
S3_URI_PREFIX = "s3://"


def _get_s3_client() -> Any:
    try:
        import boto3
        from botocore.config import Config
    except ImportError as exc:
        raise RuntimeError(
            "boto3 is required when STORAGE_BACKEND=s3. Install it via `pip install boto3`."
        ) from exc

    return boto3.client(
        "s3",
        endpoint_url=settings.STORAGE_ENDPOINT_URL or None,
        aws_access_key_id=settings.STORAGE_ACCESS_KEY,
        aws_secret_access_key=settings.STORAGE_SECRET_KEY,
        region_name=settings.STORAGE_REGION or "auto",
        config=Config(signature_version="s3v4"),
    )


def _local_path_for_key(object_key: str) -> Path:
    clean_key = object_key.lstrip("/")
    base = Path(settings.LOCAL_UPLOAD_DIR).resolve()
    dest = (base / clean_key).resolve()
    if base not in dest.parents and dest != base:
        raise ValueError("Invalid storage object key.")
    return dest


def upload_bytes(object_key: str, data: bytes, content_type: str) -> str:
    """Persist bytes to configured backend and return canonical storage reference."""
    clean_key = object_key.lstrip("/")
    backend = (settings.STORAGE_BACKEND or "local").lower()

    if backend == "local":
        dest = _local_path_for_key(clean_key)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        return f"/uploads/{clean_key}"

    if backend == "s3":
        client = _get_s3_client()
        client.put_object(
            Bucket=settings.STORAGE_BUCKET_NAME,
            Key=clean_key,
            Body=data,
            ContentType=content_type,
        )
        return f"{S3_URI_PREFIX}{settings.STORAGE_BUCKET_NAME}/{clean_key}"

    raise HTTPException(
        status_code=status.HTTP_501_NOT_IMPLEMENTED,
        detail=f"Unsupported STORAGE_BACKEND '{settings.STORAGE_BACKEND}'.",
    )


def read_storage_bytes(object_key: str) -> bytes | None:
    """Read raw object bytes from local disk or S3/R2; returns None if not found."""
    clean_key = object_key.lstrip("/")
    backend = (settings.STORAGE_BACKEND or "local").lower()

    if backend == "local":
        path = _local_path_for_key(clean_key)
        return path.read_bytes() if path.exists() else None

    if backend == "s3":
        client = _get_s3_client()
        try:
            obj = client.get_object(Bucket=settings.STORAGE_BUCKET_NAME, Key=clean_key)
            return obj["Body"].read()
        except Exception:
            return None

    return None


def resolve_storage_url(stored_ref: str | None) -> str | None:
    """Convert stored reference into a browser-accessible URL (presigned URL for private S3/R2)."""
    if not stored_ref:
        return None
    if not stored_ref.startswith(S3_URI_PREFIX):
        return stored_ref

    # Format: s3://<bucket>/<key>
    remainder = stored_ref[len(S3_URI_PREFIX) :]
    if "/" not in remainder:
        return stored_ref
    bucket, key = remainder.split("/", 1)

    public_base = (settings.STORAGE_PUBLIC_BASE_URL or "").strip().rstrip("/")
    if public_base:
        return f"{public_base}/{key}"

    client = _get_s3_client()
    return client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": key},
        ExpiresIn=settings.STORAGE_PRESIGNED_EXPIRE_SECONDS,
    )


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
    return upload_bytes(f"receipts/{safe_name}", data, content_type)


def save_invoice_pdf_bytes(invoice_number: str, pdf_bytes: bytes) -> str:
    return upload_bytes(f"invoices/{invoice_number}.pdf", pdf_bytes, "application/pdf")
