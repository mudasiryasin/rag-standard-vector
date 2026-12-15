"""Settings from config.toml, and the API key from .env."""
import tomllib
from pathlib import Path

from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]


def load_config(path: Path | None = None) -> dict:
    return tomllib.loads((path or ROOT / "config.toml").read_text(encoding="utf-8"))


def read_key(name: str, folders: list[Path] | None = None) -> str | None:
    """Look in the repo's .env, then the parent folder's .env. The value is never printed."""
    for folder in folders or [ROOT, ROOT.parent]:
        value = (dotenv_values(folder / ".env").get(name) or "").strip()
        if value:
            return value
    return None
