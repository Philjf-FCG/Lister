"""Application configuration loaded from environment / .env file."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# Anchor all relative paths to the backend/ directory so behavior doesn't depend
# on the working directory the app happens to be launched from.
BACKEND_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    ollama_base_url: str = "http://192.168.1.37:11434"
    ollama_vision_model: str = "gemma4:12b"

    local_photo_roots: str = ""

    database_path: str = "./lister.db"

    google_client_id: str = ""
    google_client_secret: str = ""
    google_redirect_uri: str = "http://localhost:8010/auth/google/callback"

    extension_origin: str = "*"

    @property
    def local_photo_root_list(self) -> list[str]:
        return [p.strip() for p in self.local_photo_roots.split(";") if p.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
