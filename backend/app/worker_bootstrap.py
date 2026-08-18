"""Isolated process bootstrap for the shared DeepSeek worker interfaces."""

from __future__ import annotations

import os
import runpy
import sys
from pathlib import Path
from typing import Sequence

from dotenv import load_dotenv

TRUSTED_DEEPSEEK_BASE_URL = "https://api.deepseek.com"
ROUTINE_BUDGET_USD = 20.0
ALLOWED_MODULES = frozenset({"app.cli", "app.deepseek_server"})


def worker_data_dir() -> Path:
    if os.name == "nt":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / "aios"


def prepare_worker_environment(env_file: Path) -> None:
    """Load the canonical key and override caller-controlled worker settings."""
    load_dotenv(env_file, override=True)
    if not os.environ.get("DEEPSEEK_API_KEY"):
        raise SystemExit("DEEPSEEK_API_KEY is missing from the configured env file")

    os.environ.update(
        {
            "DEEPSEEK_BASE_URL": TRUSTED_DEEPSEEK_BASE_URL,
            "MODEL_DEEPSEEK_FLASH": "deepseek/deepseek-chat",
            "LOCAL_DATA_DIR": str(worker_data_dir()),
            "DB_FILE_NAME": "aios.db",
            "BUDGET_USD_MONTHLY": str(ROUTINE_BUDGET_USD),
        }
    )


def run_worker_module(module: str, args: Sequence[str]) -> None:
    if module not in ALLOWED_MODULES:
        raise SystemExit(f"Unsupported worker module: {module}")
    sys.argv = [module, *args]
    runpy.run_module(module, run_name="__main__")


def main(argv: Sequence[str] | None = None) -> None:
    values = list(sys.argv[1:] if argv is None else argv)
    if not values:
        raise SystemExit("Worker module is required")
    env_file = os.environ.get("AIOS_DEEPSEEK_ENV_FILE")
    if not env_file:
        raise SystemExit("AIOS_DEEPSEEK_ENV_FILE is required")
    prepare_worker_environment(Path(env_file))
    run_worker_module(values[0], values[1:])


if __name__ == "__main__":
    main()
