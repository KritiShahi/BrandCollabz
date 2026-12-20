from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
DATA_DIR = REPO_ROOT / "data"
RESULTS_DIR = REPO_ROOT / "evaluation" / "results"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", extra="ignore", env_ignore_empty=True)

    app_env: str = "development"
    database_url: str = f"sqlite:///{BACKEND_DIR / 'creatordeal.db'}"
    cors_origins: str = "http://localhost:3000"

    llm_provider: Literal["ollama", "openai", "stub"] = "ollama"
    llm_model: str = "llama3.1"
    llm_api_key: str = ""
    embedding_model: str = ""  # blank uses the provider's default

    # Exploration in live deals. 0 always picks the highest expected reward. Training sets its own alpha.
    live_alpha: float = Field(default=0.0, ge=0, allow_inf_nan=False)

    # Caps on LLM calls, because the live link is public.
    session_llm_limit: int = 60
    daily_llm_limit: int = 1500

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
