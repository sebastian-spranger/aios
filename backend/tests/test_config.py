import pytest
from app.config import Settings


def test_default_settings():
    """Verify default configuration values."""
    s = Settings(AIOS_MODE="RUNNING", ENABLE_AUTH=False)
    assert s.APP_NAME == "AIOS - Personal AI Operating System"
    assert s.APP_VERSION == "0.2.0"
    assert s.AIOS_MODE == "RUNNING"
    assert s.ENABLE_AUTH is False
    assert s.is_paused() is False
    assert s.BUDGET_EUR_MONTHLY == 20.0
    assert "deepseek" in s.MODEL_DEEPSEEK_FLASH
    assert "gemini" in s.MODEL_GEMINI_ARCHITECT


def test_pause_modes():
    """Verify global and granular pause behaviors."""
    # 1. RUNNING Mode
    s_running = Settings(AIOS_MODE="RUNNING")
    assert s_running.is_paused() is False
    assert s_running.is_agent_paused("developer") is False
    assert s_running.is_workflow_paused("evolution") is False

    # 2. PAUSED Mode (Global Kill-Switch)
    s_paused = Settings(AIOS_MODE="PAUSED")
    assert s_paused.is_paused() is True
    assert s_paused.is_agent_paused("developer") is True
    assert s_paused.is_workflow_paused("evolution") is True

    # 3. MAINTENANCE Mode (Read-only allowed, write blocked)
    s_maint = Settings(AIOS_MODE="MAINTENANCE")
    assert s_maint.is_paused(scope="write") is True
    assert s_maint.is_paused(scope="read_only") is False

    # 4. Granular Agent Pause
    s_agent_paused = Settings(AIOS_MODE="RUNNING", PAUSED_AGENTS=["developer", "pm"])
    assert s_agent_paused.is_paused() is False
    assert s_agent_paused.is_agent_paused("developer") is True
    assert s_agent_paused.is_agent_paused("pm") is True
    assert s_agent_paused.is_agent_paused("critic") is False

    # 5. Granular Workflow Pause
    s_wf_paused = Settings(AIOS_MODE="RUNNING", PAUSED_WORKFLOWS=["evolution"])
    assert s_wf_paused.is_workflow_paused("evolution") is True
    assert s_wf_paused.is_workflow_paused("sprint_planning") is False


def test_cloud_sync_detection():
    """Verify detection of dangerous cloud-synced database paths."""
    assert Settings.is_cloud_synced_path("/example/OneDrive-Personal/data.db") is True
    assert Settings.is_cloud_synced_path("/example/Dropbox/projects/aios.db") is True
    assert Settings.is_cloud_synced_path("/example/iCloud/data.db") is True
    assert Settings.is_cloud_synced_path("/example/aios/data/aios.db") is False
    assert Settings.is_cloud_synced_path("/tmp/aios.db") is False


def test_database_paths():
    """Verify calculated database and graphify paths."""
    s = Settings()
    assert s.DB_PATH.endswith("aios.db")
    assert "sqlite+aiosqlite:///" in s.SQLALCHEMY_DATABASE_URL
    assert "graphify-out" in s.GRAPHIFY_OUT_PATH


def test_enabled_auth_requires_explicit_credentials():
    with pytest.raises(ValueError, match="AUTH_SECRET_KEY"):
        Settings(
            ENABLE_AUTH=True,
            AUTH_SECRET_KEY="",
            FOUNDER_INVITE_CODE="",
            ALLOWED_FOUNDER_EMAILS=["founder@example.com"],
        )

    with pytest.raises(ValueError, match="FOUNDER_INVITE_CODE"):
        Settings(
            ENABLE_AUTH=True,
            AUTH_SECRET_KEY="test-auth-secret",
            FOUNDER_INVITE_CODE="",
            ALLOWED_FOUNDER_EMAILS=["founder@example.com"],
        )
