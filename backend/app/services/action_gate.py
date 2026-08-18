import uuid
import json
import asyncio
from typing import Dict, Any, Optional

from app.database import get_raw_connection, init_raw_sqlite
from app.services.telegram_bot import TelegramBotService


class ActionGateService:
    """
    Human Action Gate Service (AIOS-T13 / Constitution §2.2).
    Enforces human approval before high-stakes system actions.
    """

    def __init__(self):
        init_raw_sqlite()
        self.bot = TelegramBotService()

    async def create_request(
        self,
        action_type: str,
        title: str,
        description: str,
        payload: Optional[Dict[str, Any]] = None,
        requested_by: str = "SYSTEM",
    ) -> str:
        """Creates a pending action gate and dispatches Telegram notification with inline buttons."""
        action_id = f"act_{uuid.uuid4().hex[:8]}"
        await self.bot.send_action_request(
            action_id=action_id,
            title=title,
            description=description,
            action_type=action_type,
            payload_data=payload or {},
            requested_by=requested_by,
        )
        return action_id

    def get_status(self, action_id: str) -> Dict[str, Any]:
        """Retrieves current action request status."""
        conn = get_raw_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("SELECT * FROM action_requests WHERE id = ?;", (action_id,))
            row = cursor.fetchone()
            if not row:
                return {"status": "NOT_FOUND", "action_id": action_id}
            return dict(row)
        finally:
            conn.close()

    def resolve_request(
        self,
        action_id: str,
        approved: bool,
        resolved_by: str = "FOUNDER",
        notes: str = "",
    ) -> Dict[str, Any]:
        """Manually or programmatically resolves an action gate request."""
        status_text = "APPROVED" if approved else "REJECTED"
        conn = get_raw_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                UPDATE action_requests
                SET status = ?, resolved_by = ?, resolution_notes = ?, resolved_at = CURRENT_TIMESTAMP
                WHERE id = ?;
            """, (status_text, resolved_by, notes, action_id))
            conn.commit()

            cursor.execute("SELECT * FROM action_requests WHERE id = ?;", (action_id,))
            updated = cursor.fetchone()
            return dict(updated) if updated else {"status": status_text, "action_id": action_id}
        finally:
            conn.close()

    async def wait_for_approval(
        self,
        action_id: str,
        timeout_seconds: float = 30.0,
        poll_interval: float = 1.0,
    ) -> bool:
        """Asynchronously polls until action gate is approved, rejected, or timed out."""
        elapsed = 0.0
        while elapsed < timeout_seconds:
            status_info = self.get_status(action_id)
            curr = status_info.get("status")
            if curr == "APPROVED":
                return True
            elif curr in ("REJECTED", "EXPIRED", "NOT_FOUND"):
                return False

            await asyncio.sleep(poll_interval)
            elapsed += poll_interval

        return False
