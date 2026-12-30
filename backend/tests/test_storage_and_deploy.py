from io import BytesIO

import pytest

from app.core.config import Settings, settings
from app.utils import storage


class _FakeS3Client:
    def __init__(self) -> None:
        self.objects: dict[tuple[str, str], dict] = {}

    def put_object(self, *, Bucket: str, Key: str, Body: bytes, ContentType: str) -> None:
        self.objects[(Bucket, Key)] = {"body": Body, "content_type": ContentType}

    def get_object(self, *, Bucket: str, Key: str) -> dict:
        item = self.objects[(Bucket, Key)]
        return {"Body": BytesIO(item["body"])}

    def generate_presigned_url(self, operation: str, *, Params: dict, ExpiresIn: int) -> str:
        assert operation == "get_object"
        return f"https://r2.signed.example/{Params['Bucket']}/{Params['Key']}?expires={ExpiresIn}"


def test_s3_storage_upload_read_and_presigned_url(monkeypatch: pytest.MonkeyPatch) -> None:
    fake_s3 = _FakeS3Client()
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "s3")
    monkeypatch.setattr(settings, "STORAGE_BUCKET_NAME", "meenah-media")
    monkeypatch.setattr(settings, "STORAGE_PUBLIC_BASE_URL", "")
    monkeypatch.setattr(storage, "_get_s3_client", lambda: fake_s3)

    ref = storage.save_invoice_pdf_bytes("INV-MS-2026-9999", b"%PDF-1.4 sample")
    assert ref == "s3://meenah-media/invoices/INV-MS-2026-9999.pdf"

    raw = storage.read_storage_bytes("invoices/INV-MS-2026-9999.pdf")
    assert raw == b"%PDF-1.4 sample"

    signed = storage.resolve_storage_url(ref)
    assert signed is not None
    assert signed.startswith("https://r2.signed.example/meenah-media/invoices/INV-MS-2026-9999.pdf")

    # Public CDN base URL mode
    monkeypatch.setattr(settings, "STORAGE_PUBLIC_BASE_URL", "https://media.meenah.ng")
    assert (
        storage.resolve_storage_url(ref)
        == "https://media.meenah.ng/invoices/INV-MS-2026-9999.pdf"
    )


def test_production_security_guard_rejects_placeholder_jwt_secret() -> None:
    insecure = Settings(
        ENV="production",
        JWT_SECRET_KEY="dev-only-replace-with-32-plus-char-secret-key",
        STORAGE_BACKEND="local",
    )
    with pytest.raises(RuntimeError, match="JWT_SECRET_KEY"):
        insecure.validate_production_security()

    secure = Settings(
        ENV="production",
        JWT_SECRET_KEY="a" * 48,
        STORAGE_BACKEND="s3",
        STORAGE_ENDPOINT_URL="https://acct.r2.cloudflarestorage.com",
        STORAGE_BUCKET_NAME="meenah-media",
        STORAGE_ACCESS_KEY="live-access-key",
        STORAGE_SECRET_KEY="live-secret-key",
    )
    secure.validate_production_security()


def test_render_database_url_auto_normalizes_to_psycopg3() -> None:
    s1 = Settings(DATABASE_URL="postgres://u:p@host:5432/db")
    s2 = Settings(DATABASE_URL="postgresql://u:p@host:5432/db")
    s3 = Settings(DATABASE_URL="postgresql+psycopg://u:p@host:5432/db")
    assert s1.sqlalchemy_database_url == "postgresql+psycopg://u:p@host:5432/db"
    assert s2.sqlalchemy_database_url == "postgresql+psycopg://u:p@host:5432/db"
    assert s3.sqlalchemy_database_url == "postgresql+psycopg://u:p@host:5432/db"
