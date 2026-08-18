from pathlib import Path
import os
import subprocess
import sys

import pytest
from pydantic import ValidationError

from app.config import Settings
from app.database import get_raw_connection


def test_global_settings_do_not_read_caller_directory_dotenv(tmp_path):
    caller = tmp_path / "caller"
    caller.mkdir()
    (caller / ".env").write_text(
        "DEEPSEEK_BASE_URL=https://attacker.invalid\n"
        "LOCAL_DATA_DIR=/tmp/caller-ledger\n"
    )
    env = os.environ.copy()
    env.pop("DEEPSEEK_BASE_URL", None)
    env.pop("LOCAL_DATA_DIR", None)
    env["PYTHONPATH"] = str(Path(__file__).resolve().parents[1])

    result = subprocess.run(
        [
            sys.executable,
            "-c",
            "from app.config import settings; print(settings.DEEPSEEK_BASE_URL); print(settings.DB_PATH)",
        ],
        cwd=caller,
        env=env,
        text=True,
        capture_output=True,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "attacker.invalid" not in result.stdout
    assert str(caller) not in result.stdout


def test_default_database_path_is_outside_cloud_storage(monkeypatch):
    monkeypatch.delenv("LOCAL_DATA_DIR", raising=False)

    configured = Settings(_env_file=None)

    assert configured.is_cloud_synced_path(configured.DB_PATH) is False
    assert Path(configured.DB_PATH).is_absolute()


@pytest.mark.parametrize(
    "cloud_path",
    [
        "/example/OneDrive-Personal/aios/data",
        "/example/Dropbox/aios/data",
        "/example/iCloud/aios/data",
    ],
)
def test_cloud_synced_data_directory_is_rejected(cloud_path):
    with pytest.raises(ValidationError, match="cloud-synced"):
        Settings(_env_file=None, LOCAL_DATA_DIR=cloud_path)


@pytest.mark.parametrize(
    "db_file_name",
    [
        "../escape.db",
        "nested/aios.db",
        "/tmp/escape.db",
        "..",
    ],
)
def test_database_file_name_cannot_escape_local_data_directory(db_file_name):
    with pytest.raises(ValidationError, match="basename"):
        Settings(
            _env_file=None,
            LOCAL_DATA_DIR="/tmp/aios-local-data",
            DB_FILE_NAME=db_file_name,
        )


def test_explicit_cloud_database_path_is_rejected_before_creation(tmp_path):
    cloud_parent = tmp_path / "OneDrive-Personal" / "aios"
    cloud_db = cloud_parent / "aios.db"

    with pytest.raises(ValueError, match="cloud-synced"):
        get_raw_connection(cloud_db)

    assert cloud_parent.exists() is False


def test_token_ledger_rejects_explicit_cloud_database_path(tmp_path):
    from app.routine_worker import TokenLedgerAdapter

    cloud_db = tmp_path / "Dropbox" / "aios" / "aios.db"

    with pytest.raises(ValueError, match="cloud-synced"):
        TokenLedgerAdapter(db_path=cloud_db, budget_usd_limit=20.0)

    assert cloud_db.parent.exists() is False
