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

    # Storage
    STORAGE_BACKEND: str = "local"
    LOCAL_UPLOAD_DIR: str = "./uploads"
    STORAGE_ENDPOINT_URL: str = ""
    STORAGE_BUCKET_NAME: str = "meenah-media"
    STORAGE_ACCESS_KEY: str = ""
    STORAGE_SECRET_KEY: str = ""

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
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
