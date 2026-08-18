from dataclasses import dataclass
import os
from pathlib import Path

from dotenv import load_dotenv


ROOT_DIR = Path(__file__).resolve().parents[2]
load_dotenv(ROOT_DIR / ".env")
load_dotenv(ROOT_DIR.parent / ".env")

DEFAULT_SQLITE_PATH = (ROOT_DIR / "data" / "bible_ai.local.db").as_posix()


def env_list(name: str) -> list[str]:
    value = os.getenv(name, "")
    return [item.strip() for item in value.split(",") if item.strip()]


@dataclass(frozen=True)
class Settings:
    openai_api_key: str | None = os.getenv("OPENAI_API_KEY")
    openai_org_id: str | None = os.getenv("OPENAI_ORG_ID") or None
    openai_project_id: str | None = os.getenv("OPENAI_PROJECT_ID") or None
    openai_model: str = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    openai_fallback_models: list[str] = None
    openai_transcribe_model: str = os.getenv(
        "OPENAI_TRANSCRIBE_MODEL", "whisper-1"
    )
    openai_transcribe_fallback_models: list[str] = None
    openai_tts_model: str = os.getenv("OPENAI_TTS_MODEL", "tts-1")
    openai_tts_fallback_models: list[str] = None
    openai_tts_voice: str = os.getenv("OPENAI_TTS_VOICE", "alloy")
    frontend_origin: str = os.getenv("FRONTEND_ORIGIN", "http://localhost:5173")
    database_url: str = os.getenv(
        "DATABASE_URL",
        f"sqlite:///{DEFAULT_SQLITE_PATH}",
    )
    bible_translation: str = os.getenv("BIBLE_TRANSLATION", "Tamil Catholic Bible")

    def __post_init__(self) -> None:
        object.__setattr__(
            self,
            "openai_fallback_models",
            env_list("OPENAI_FALLBACK_MODELS"),
        )
        object.__setattr__(
            self,
            "openai_transcribe_fallback_models",
            env_list("OPENAI_TRANSCRIBE_FALLBACK_MODELS"),
        )
        object.__setattr__(
            self,
            "openai_tts_fallback_models",
            env_list("OPENAI_TTS_FALLBACK_MODELS"),
        )


settings = Settings()
