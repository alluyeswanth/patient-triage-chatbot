"""Configuration loading.

Loads settings from backend/.env using python-dotenv. If .env does not
exist it is created with placeholder values. An existing .env is never
overwritten, so you can drop in your own file with your real key.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

APP_VERSION = "1.2.0"  # shown by GET /health so you can check which build is running

BACKEND_DIR = Path(__file__).resolve().parent
ENV_PATH = BACKEND_DIR / ".env"

DEFAULT_ENV_CONTENT = """OPENAI_API_KEY=your_openai_api_key_here
OPENAI_MODEL=gpt-4o-mini
LLM_ENABLED=false
DATABASE_URL=sqlite:///./patient_triage.db
"""

# Values that mean "no real key has been configured yet".
PLACEHOLDER_KEYS = {"", "your_openai_api_key_here", "your_api_key_here"}


def ensure_env_file(path: Path = ENV_PATH) -> bool:
    """Create .env with placeholders if missing. Returns True if created."""
    if path.exists():
        return False
    path.write_text(DEFAULT_ENV_CONTENT, encoding="utf-8")
    return True


def load_environment(path: Path = ENV_PATH) -> None:
    ensure_env_file(path)
    # override=False: variables already set in the shell/container win.
    load_dotenv(path, override=False)


@dataclass(frozen=True)
class Settings:
    openai_api_key: str
    openai_model: str
    llm_enabled: bool
    database_url: str

    @property
    def llm_usable(self) -> bool:
        """LLM is used only if enabled AND a real (non-placeholder) key exists."""
        return self.llm_enabled and self.openai_api_key.strip() not in PLACEHOLDER_KEYS

    def __repr__(self) -> str:  # never print the key
        return (
            f"Settings(openai_model={self.openai_model!r}, llm_enabled={self.llm_enabled}, "
            f"database_url={self.database_url!r}, openai_api_key='***')"
        )


def get_settings() -> Settings:
    """Read settings from the environment each call (keeps tests simple)."""
    return Settings(
        openai_api_key=os.getenv("OPENAI_API_KEY", ""),
        openai_model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        llm_enabled=os.getenv("LLM_ENABLED", "false").strip().lower() in {"1", "true", "yes"},
        database_url=os.getenv("DATABASE_URL", "sqlite:///./patient_triage.db"),
    )
