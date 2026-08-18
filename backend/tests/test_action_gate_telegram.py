import pytest
import asyncio
from app.database import init_raw_sqlite, get_raw_connection
from app.config import settings
from app.services.telegram_bot import TelegramBotService
from app.services.action_gate import ActionGateService


@pytest.fixture(autouse=True)
def clean_action_db():
    init_raw_sqlite()
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("DELETE FROM action_requests;")
    conn.commit()
    conn.close()


@pytest.mark.asyncio
async def test_action_gate_creation_and_resolution():
    gate = ActionGateService()
    action_id = await gate.create_request(
        action_type="MERGE_MAIN",
        title="Merge task/auth-fix into main",
        description="Diff includes 3 files (+45/-10).",
        payload={"branch": "task/auth-fix", "commit": "a1b2c3d"},
        requested_by="GIT_SERVER",
    )

    assert action_id.startswith("act_")

    # Check pending
    info = gate.get_status(action_id)
    assert info["status"] == "PENDING"
    assert info["action_type"] == "MERGE_MAIN"

    # Resolve approval
    resolved = gate.resolve_request(action_id, approved=True, resolved_by="operator")
    assert resolved["status"] == "APPROVED"
    assert resolved["resolved_by"] == "operator"


@pytest.mark.asyncio
async def test_action_gate_rejection():
    gate = ActionGateService()
    action_id = await gate.create_request(
        action_type="KILL_SWITCH",
        title="Emergency Kill Switch Request",
        description="Anomalous token burn detected.",
        requested_by="EVOLUTION_ENGINE",
    )

    # Reject
    resolved = gate.resolve_request(action_id, approved=False, resolved_by="operator", notes="False alarm.")
    assert resolved["status"] == "REJECTED"
    assert resolved["resolution_notes"] == "False alarm."


@pytest.mark.asyncio
async def test_telegram_bot_inline_callback_flow():
    bot = TelegramBotService()
    action_id = "act_test_callback_123"

    # Seed action request
    conn = get_raw_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO action_requests (id, action_type, title, description, status, requested_by)
        VALUES (?, 'PROMOTE_C3', 'Promote Rule to C3', 'Description', 'PENDING', 'PROMOTION_ENGINE');
    """, (action_id,))
    conn.commit()
    conn.close()

    # Simulate Telegram Inline Button Click (Approve)
    res = await bot.handle_callback_query(
        callback_query_id="cq_999",
        callback_data=f"approve:{action_id}",
        user_id="12345678",
    )

    assert res["status"] == "SUCCESS"
    assert res["resolution"] == "APPROVED"

    # Verify DB update
    gate = ActionGateService()
    status_info = gate.get_status(action_id)
    assert status_info["status"] == "APPROVED"
    assert status_info["resolved_by"] == "telegram_12345678"


@pytest.mark.asyncio
async def test_telegram_bot_remote_commands():
    bot = TelegramBotService()

    # 1. /status command
    status_reply = await bot.handle_command("/status", user_id="12345678")
    assert "AIOS STATUS REPORT" in status_reply
    assert "System Mode:" in status_reply

    # 2. /pause command
    pause_reply = await bot.handle_command("/pause", user_id="12345678")
    assert "AIOS PAUSED" in pause_reply
    assert settings.AIOS_MODE == "PAUSED"

    # 3. /resume command
    resume_reply = await bot.handle_command("/resume", user_id="12345678")
    assert "AIOS RESUMED" in resume_reply
    assert settings.AIOS_MODE == "RUNNING"

    # 4. /kill command
    kill_reply = await bot.handle_command("/kill", user_id="12345678")
    assert "EMERGENCY KILL-SWITCH" in kill_reply
    assert settings.AIOS_MODE == "DISABLED"

    # Reset back to RUNNING for subsequent tests
    settings.AIOS_MODE = "RUNNING"
