from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application configuration, loaded from environment / .env."""

    database_url: str = "sqlite:///./textanalysis.db"
    secret_key: str = "dev-only-insecure-key-change-me"
    access_token_expire_minutes: int = 480

    model_name: str = "distilbert-base-uncased-finetuned-sst-2-english"
    embedding_model_name: str = "all-MiniLM-L6-v2"

    upload_dir: str = "./uploads"
    report_dir: str = "./reports"
    max_upload_mb: int = 15

    model_config = SettingsConfigDict(env_file=".env", extra="ignore",protected_namespaces=())


settings = Settings()

# Make sure runtime directories exist regardless of where the app is launched from.
Path(settings.upload_dir).mkdir(parents=True, exist_ok=True)
Path(settings.report_dir).mkdir(parents=True, exist_ok=True)
