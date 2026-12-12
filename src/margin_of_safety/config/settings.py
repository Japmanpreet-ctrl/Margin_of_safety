"""Configuration loader for Margin of Safety Agent."""

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Optional


def _parse_bool(value: str, default: bool = True) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val


@dataclass(frozen=True)
class Settings:
    """Application settings loaded from environment variables."""

    dry_run: bool
    log_level: str
    timezone: str
    project_root: Path
    data_dir: Path
    output_dir: Path
    sqlite_db_path: Path
    openmontage_dir: Optional[Path]
    piper_bin: str
    piper_model_path: Optional[Path]
    youtubeuploader_bin: str
    ollama_base_url: str
    ollama_model: str
    youtube_client_secrets: Optional[Path]
    youtube_token_cache: Optional[Path]
    youtube_enabled: bool = False
    youtube_upload_privacy: str = "private"
    youtube_auto_publish: bool = False
    youtube_auto_schedule: bool = False
    youtube_notify_subscribers: bool = False
    daily_automation_enabled: bool = False

    @classmethod
    def load(cls, env_file: Optional[Path] = None) -> "Settings":
        """Load settings from optional .env file and environment variables."""
        if env_file is not None:
            _load_dotenv(env_file)
        else:
            default_env = Path.cwd() / ".env"
            _load_dotenv(default_env)

        project_root = Path(os.environ.get("PROJECT_ROOT", str(Path.cwd()))).resolve()
        data_dir = Path(os.environ.get("DATA_DIR", str(project_root / "data"))).resolve()
        output_dir = Path(os.environ.get("OUTPUT_DIR", str(project_root / "output"))).resolve()
        sqlite_db_path = Path(
            os.environ.get("SQLITE_DB_PATH", str(data_dir / "margin_of_safety.db"))
        ).resolve()

        om_raw = os.environ.get("OPENMONTAGE_DIR", "").strip()
        piper_model_raw = os.environ.get("PIPER_MODEL_PATH", "").strip()
        secrets_raw = os.environ.get("YOUTUBE_CLIENT_SECRETS", "").strip()
        token_raw = os.environ.get("YOUTUBE_TOKEN_CACHE", "").strip()

        return cls(
            dry_run=_parse_bool(os.environ.get("DRY_RUN", "true"), default=True),
            log_level=os.environ.get("LOG_LEVEL", "INFO").upper(),
            timezone=os.environ.get("TIMEZONE", "Asia/Kolkata"),
            project_root=project_root,
            data_dir=data_dir,
            output_dir=output_dir,
            sqlite_db_path=sqlite_db_path,
            openmontage_dir=Path(om_raw).resolve() if om_raw else None,
            piper_bin=os.environ.get("PIPER_BIN", "piper"),
            piper_model_path=Path(piper_model_raw).resolve() if piper_model_raw else None,
            youtubeuploader_bin=os.environ.get("YOUTUBEUPLOADER_BIN", "youtubeuploader"),
            ollama_base_url=os.environ.get("OLLAMA_BASE_URL", "http://localhost:11434"),
            ollama_model=os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct"),
            youtube_client_secrets=Path(secrets_raw).resolve() if secrets_raw else None,
            youtube_token_cache=Path(token_raw).resolve() if token_raw else None,
            youtube_enabled=_parse_bool(os.environ.get("YOUTUBE_ENABLED", "false"), default=False),
            youtube_upload_privacy=os.environ.get("YOUTUBE_UPLOAD_PRIVACY", "private").strip().lower(),
            youtube_auto_publish=_parse_bool(os.environ.get("YOUTUBE_AUTO_PUBLISH", "false"), default=False),
            youtube_auto_schedule=_parse_bool(os.environ.get("YOUTUBE_AUTO_SCHEDULE", "false"), default=False),
            youtube_notify_subscribers=_parse_bool(os.environ.get("YOUTUBE_NOTIFY_SUBSCRIBERS", "false"), default=False),
            daily_automation_enabled=_parse_bool(os.environ.get("DAILY_AUTOMATION_ENABLED", "false"), default=False),
        )
