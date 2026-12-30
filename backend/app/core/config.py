from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # App & Database
    ENV: str = "development"
    APP_NAME: str = "Meenah Shawarma API"
    DATABASE_URL: str = "postgresql+psycopg://postgres:postgres@localhost:5432/meenah_shawarma"
    JWT_SECRET_KEY: str = "dev-only-replace-with-32-plus-char-secret-key"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_EXPIRE_MINUTES: int = 720
    DRAFT_ORDER_TTL_MINUTES: int = 120

    # CORS & Frontend
    FRONTEND_BASE_URL: str = "http://localhost:5173"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    # Storage (local or s3 for Cloudflare R2 / Supabase Storage)
    STORAGE_BACKEND: str = "local"
    LOCAL_UPLOAD_DIR: str = "./uploads"
    STORAGE_ENDPOINT_URL: str = ""
    STORAGE_REGION: str = "auto"
    STORAGE_BUCKET_NAME: str = "meenah-media"
    STORAGE_ACCESS_KEY: str = ""
    STORAGE_SECRET_KEY: str = ""
    STORAGE_PUBLIC_BASE_URL: str = ""
    STORAGE_PRESIGNED_EXPIRE_SECONDS: int = 3600

    # Meta WhatsApp Cloud API (Phase 3)
    WHATSAPP_VERIFY_TOKEN: str = ""
    WHATSAPP_APP_SECRET: str = ""
    WHATSAPP_ACCESS_TOKEN: str = ""
    WHATSAPP_PHONE_NUMBER_ID: str = ""

    # Decoupled AI Extraction Service (Phase 3)
    AI_PROVIDER: str = "gemini"
    AI_API_KEY: str = ""
    AI_MODEL_NAME: str = "gemini-2.5-flash"
    AI_CONFIDENCE_HIGH_THRESHOLD: float = 0.85
    AI_CONFIDENCE_MEDIUM_THRESHOLD: float = 0.60

    @property
    def sqlalchemy_database_url(self) -> str:
        url = self.DATABASE_URL.strip()
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://") :]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://") :]
        return url

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]

    def validate_production_security(self) -> None:
        if self.ENV.lower() != "production":
            return
        if (
            len(self.JWT_SECRET_KEY) < 32
            or self.JWT_SECRET_KEY.startswith("dev-only-")
            or self.JWT_SECRET_KEY.startswith("replace-with-")
        ):
            raise RuntimeError(
                "Refusing to start in production with a weak or placeholder JWT_SECRET_KEY (must be >= 32 chars)."
            )
        if self.STORAGE_BACKEND.lower() == "s3":
            missing = [
                name
                for name, val in (
                    ("STORAGE_ENDPOINT_URL", self.STORAGE_ENDPOINT_URL),
                    ("STORAGE_BUCKET_NAME", self.STORAGE_BUCKET_NAME),
                    ("STORAGE_ACCESS_KEY", self.STORAGE_ACCESS_KEY),
                    ("STORAGE_SECRET_KEY", self.STORAGE_SECRET_KEY),
                )
                if not val or val.startswith("your-")
            ]
            if missing:
                raise RuntimeError(
                    f"Missing S3/R2 storage configuration in production: {', '.join(missing)}"
                )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
