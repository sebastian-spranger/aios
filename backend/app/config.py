import os
import json
import sys
from pathlib import Path
from typing import List, Literal, Union, Any
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field, field_validator, model_validator


_CLOUD_PATH_SIGNATURES = (
    "onedrive",
    "dropbox",
    "icloud",
    "google drive",
    "cloudstorage",
)

_AIOS_ROOT = Path(__file__).resolve().parents[2]


def _is_cloud_synced_path(path: str) -> bool:
    path_lower = str(path).lower()
    return any(signature in path_lower for signature in _CLOUD_PATH_SIGNATURES)


def validate_local_database_path(path: str | Path) -> Path:
    """Resolve and reject SQLite paths inside cloud-synced storage."""
    resolved = Path(path).expanduser().resolve()
    if _is_cloud_synced_path(str(resolved)):
        raise ValueError("AIOS SQLite database cannot live in cloud-synced storage")
    return resolved


def _default_local_data_dir() -> str:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return str(base / "aios")


class Settings(BaseSettings):
    """
    AIOS Master Configuration & System State Controller.
    Built on Pydantic Settings V2 with strict type validation,
    deterministic path calculation, and Emergency Kill-Switch gates.
    """
    model_config = SettingsConfigDict(
        env_file=(str(_AIOS_ROOT / "backend" / ".env"), str(_AIOS_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # ---------------------------------------------------------------------------
    # Application & Environment
    # ---------------------------------------------------------------------------
    APP_NAME: str = "AIOS - Personal AI Operating System"
    APP_VERSION: str = "0.2.0"
    DEBUG: bool = False
    HOST: str = "127.0.0.1"
    PORT: int = 8000

    # ---------------------------------------------------------------------------
    # System Mode & Emergency Kill-Switch (AIOS Constitution §6)
    # ---------------------------------------------------------------------------
    AIOS_MODE: Literal["RUNNING", "PAUSED", "MAINTENANCE", "DISABLED"] = Field(
        default="RUNNING",
        description="Global execution mode. PAUSED/DISABLED blocks all agent runs immediately."
    )
    PAUSED_AGENTS: Union[List[str], str] = Field(
        default_factory=list,
        description="List of specific agent names to pause (e.g. ['developer', 'pm'])"
    )
    PAUSED_WORKFLOWS: Union[List[str], str] = Field(
        default_factory=list,
        description="List of specific workflow names to pause (e.g. ['evolution', 'sprint_planning'])"
    )

    # ---------------------------------------------------------------------------
    # Paths & Locality (AIOS Constitution §2.3 - Law of Database Locality)
    # ---------------------------------------------------------------------------
    WORKSPACE_ROOT: str = str(_AIOS_ROOT)
    LOCAL_DATA_DIR: str = Field(
        default_factory=_default_local_data_dir,
        validate_default=True,
        description="Local-only directory for SQLite and other mutable AIOS data",
    )
    DB_FILE_NAME: str = "aios.db"

    @field_validator("LOCAL_DATA_DIR")
    @classmethod
    def require_local_data_directory(cls, value: str) -> str:
        resolved = str(Path(value).expanduser().resolve())
        if _is_cloud_synced_path(resolved):
            raise ValueError("LOCAL_DATA_DIR must not be inside cloud-synced storage")
        return resolved

    @field_validator("DB_FILE_NAME")
    @classmethod
    def require_database_basename(cls, value: str) -> str:
        cleaned = value.strip()
        path = Path(cleaned)
        if not cleaned or cleaned in {".", ".."} or path.is_absolute() or path.name != cleaned:
            raise ValueError("DB_FILE_NAME must be a basename without directory components")
        return cleaned

    @property
    def DB_PATH(self) -> str:
        """Returns the absolute path to the local SQLite database."""
        data_dir = Path(self.LOCAL_DATA_DIR).expanduser().resolve()
        db_path = validate_local_database_path(data_dir / self.DB_FILE_NAME)
        try:
            db_path.relative_to(data_dir)
        except ValueError as exc:
            raise ValueError("AIOS SQLite database must remain inside LOCAL_DATA_DIR") from exc
        return str(db_path)

    @property
    def SQLALCHEMY_DATABASE_URL(self) -> str:
        return f"sqlite+aiosqlite:///{self.DB_PATH}"

    @property
    def GRAPHIFY_OUT_PATH(self) -> str:
        return str(Path(self.WORKSPACE_ROOT) / "graphify-out")

    # ---------------------------------------------------------------------------
    # AI API Keys & Provider Endpoints
    # ---------------------------------------------------------------------------
    DEEPSEEK_API_KEY: str = Field(default="", description="DeepSeek API Key")
    DEEPSEEK_BASE_URL: str = "https://api.deepseek.com"
    GEMINI_API_KEY: str = Field(default="", description="Google Gemini API Key")
    ANTHROPIC_API_KEY: str = Field(default="", description="Anthropic API Key")
    GROQ_API_KEY: str = Field(default="", description="Groq API Key")
    XAI_API_KEY: str = Field(default="", description="xAI API key for optional Grok calls")
    XAI_BASE_URL: str = "https://api.x.ai/v1"

    # Standard Model Identifiers
    MODEL_GEMINI_ARCHITECT: str = "gemini/gemini-2.5-pro"
    MODEL_DEEPSEEK_FLASH: str = "deepseek/deepseek-chat"
    MODEL_DEEPSEEK_PRO: str = "deepseek/deepseek-reasoner"
    MODEL_GROK: str = "grok-4.7"

    DEFAULT_FAST_MODEL: str = "deepseek-flash"
    DEFAULT_REASONING_MODEL: str = "deepseek-v4-pro"

    # ---------------------------------------------------------------------------
    # Telegram Gateway & Human Action Gate (AIOS Constitution §2.2)
    # ---------------------------------------------------------------------------
    TELEGRAM_BOT_TOKEN: str = Field(default="", description="Telegram Bot Token for Action Gates")
    TELEGRAM_CHAT_ID: str = Field(default="", description="Telegram Chat ID of Founder")

    # ---------------------------------------------------------------------------
    # Financial Budget & Rate Limiting
    # ---------------------------------------------------------------------------
    BUDGET_EUR_MONTHLY: float = 20.0
    BUDGET_USD_MONTHLY: float = 20.0

    # ---------------------------------------------------------------------------
    # Authentication & Access Control (Disabled by default for local 1-person OS)
    # ---------------------------------------------------------------------------
    ENABLE_AUTH: bool = Field(default=False, description="Set True only when deploying to public web")
    AUTH_SECRET_KEY: str = ""
    FOUNDER_INVITE_CODE: str = ""
    ALLOWED_FOUNDER_EMAILS: Union[List[str], str] = Field(
        default_factory=list
    )
    CLERK_PUBLISHABLE_KEY: str = ""
    CLERK_SECRET_KEY: str = ""
    CLERK_JWT_KEY: str = ""
    CLERK_JWT_ISSUER: str = ""
    CLERK_JWT_AUDIENCE: str = ""
    ALLOWED_ORIGINS: Union[List[str], str] = Field(
        default_factory=lambda: ["http://localhost:5173", "http://localhost:3000"]
    )

    # ---------------------------------------------------------------------------
    # Validators for String / Comma-Separated Envs
    # ---------------------------------------------------------------------------
    @field_validator("ALLOWED_FOUNDER_EMAILS", "PAUSED_AGENTS", "PAUSED_WORKFLOWS", "ALLOWED_ORIGINS", mode="after")
    @classmethod
    def normalize_list_fields(cls, value: Any) -> List[str]:
        if isinstance(value, list):
            return [str(v).strip() for v in value if str(v).strip()]
        if isinstance(value, str):
            val_str = value.strip()
            if not val_str:
                return []
            if val_str.startswith("[") and val_str.endswith("]"):
                try:
                    parsed = json.loads(val_str)
                    return [str(v).strip() for v in parsed if str(v).strip()]
                except Exception:
                    pass
            return [e.strip() for e in val_str.split(",") if e.strip()]
        return []

    @model_validator(mode="after")
    def validate_enabled_authentication(self) -> "Settings":
        if self.ENABLE_AUTH:
            if not self.AUTH_SECRET_KEY:
                raise ValueError("AUTH_SECRET_KEY is required when ENABLE_AUTH=true")
            if not self.FOUNDER_INVITE_CODE:
                raise ValueError("FOUNDER_INVITE_CODE is required when ENABLE_AUTH=true")
            if not self.ALLOWED_FOUNDER_EMAILS:
                raise ValueError("ALLOWED_FOUNDER_EMAILS is required when ENABLE_AUTH=true")
        return self

    # ---------------------------------------------------------------------------
    # Pause & Safety Helper Methods
    # ---------------------------------------------------------------------------
    def is_paused(self, scope: str = "system") -> bool:
        """
        Deterministic check if the system or a specific subsystem is paused.
        Returns True if execution should be blocked.
        """
        if self.AIOS_MODE in ("PAUSED", "DISABLED"):
            return True
        if self.AIOS_MODE == "MAINTENANCE" and scope != "read_only":
            return True
        return False

    def is_agent_paused(self, agent_name: str) -> bool:
        """Checks if a specific agent is paused."""
        if self.is_paused(scope="agent"):
            return True
        paused_list = self.PAUSED_AGENTS if isinstance(self.PAUSED_AGENTS, list) else [self.PAUSED_AGENTS]
        return agent_name.lower().strip() in [a.lower().strip() for a in paused_list]

    def is_workflow_paused(self, workflow_name: str) -> bool:
        """Checks if a specific workflow is paused."""
        if self.is_paused(scope="workflow"):
            return True
        paused_list = self.PAUSED_WORKFLOWS if isinstance(self.PAUSED_WORKFLOWS, list) else [self.PAUSED_WORKFLOWS]
        return workflow_name.lower().strip() in [w.lower().strip() for w in paused_list]

    @staticmethod
    def is_cloud_synced_path(path: str) -> bool:
        """
        Detects whether a path resides inside cloud-synced storage
        (OneDrive, Dropbox, iCloud, Google Drive) to prevent database corruption.
        """
        return _is_cloud_synced_path(path)


# Global singleton instance
settings = Settings()
