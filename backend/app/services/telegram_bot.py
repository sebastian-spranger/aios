import json
import logging
import sqlite3
import httpx
from typing import Dict, Any, Optional, List, Tuple
from datetime import datetime

from app.config import settings
from app.database import get_raw_connection, init_raw_sqlite

logger = logging.getLogger("aios.telegram_bot")


class TelegramBotService:
    """
    Telegram Human Action Gate Bot (AIOS-T13 / Constitution §2.2).
    Provides real-time founder inline approvals (Approve / Reject)
    and remote system management (/status, /pause, /resume, /kill).
    Built on async HTTPX conforming to ADR-004.
    """

    def __init__(
        self,
        bot_token: Optional[str] = None,
        chat_id: Optional[str] = None,
        base_url: str = "https://api.telegram.org",
    ):
        self.bot_token = bot_token or settings.TELEGRAM_BOT_TOKEN
        self.chat_id = chat_id or settings.TELEGRAM_CHAT_ID
        self.base_url = f"{base_url}/bot{self.bot_token}"
        init_raw_sqlite()

    @property
    def is_configured(self) -> bool:
        """Returns True if bot token and founder chat ID are set."""
        return bool(self.bot_token and self.chat_id)

    async def send_notification(self, text: str, parse_mode: str = "HTML") -> bool:
        """Sends a standard text notification to the founder."""
        if not self.is_configured:
            logger.info(f"[Telegram Mock] Notification: {text}")
            return True

        url = f"{self.base_url}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": parse_mode,
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.post(url, json=payload)
                return res.status_code == 200
            except Exception as e:
                logger.error(f"Failed to send Telegram notification: {e}")
                return False

    async def send_action_request(
        self,
        action_id: str,
        title: str,
        description: str,
        action_type: str,
        payload_data: Optional[Dict[str, Any]] = None,
        requested_by: str = "SYSTEM",
    ) -> bool:
        """
        Registers an action request in SQLite and sends interactive inline buttons to Telegram.
        """
        conn = get_raw_connection()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT OR REPLACE INTO action_requests (
                    id, action_type, title, description, payload, status, requested_by
                ) VALUES (?, ?, ?, ?, ?, 'PENDING', ?);
            """, (
                action_id,
                action_type,
                title,
                description,
                json.dumps(payload_data or {}),
                requested_by,
            ))
            conn.commit()
        finally:
            conn.close()

        message_text = (
            f"🚨 <b>AIOS ACTION GATE: APPROVAL REQUIRED</b>\n\n"
            f"<b>Action:</b> {title}\n"
            f"<b>Type:</b> <code>{action_type}</code>\n"
            f"<b>ID:</b> <code>{action_id}</code>\n"
            f"<b>Requested By:</b> {requested_by}\n\n"
            f"<b>Details:</b>\n{description}\n"
        )

        inline_keyboard = {
            "inline_keyboard": [
                [
                    {"text": "✅ Approve", "callback_data": f"approve:{action_id}"},
                    {"text": "❌ Reject", "callback_data": f"reject:{action_id}"},
                ]
            ]
        }

        if not self.is_configured:
            logger.info(f"[Telegram Mock] Action Request {action_id} sent with inline buttons.")
            return True

        url = f"{self.base_url}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": message_text,
            "parse_mode": "HTML",
            "reply_markup": inline_keyboard,
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.post(url, json=payload)
                return res.status_code == 200
            except Exception as e:
                logger.error(f"Failed to dispatch Telegram action gate: {e}")
                return False

    async def handle_callback_query(
        self,
        callback_query_id: str,
        callback_data: str,
        user_id: str,
        message_id: Optional[int] = None,
        chat_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Handles inline button clicks (approve:<id> or reject:<id>).
        """
        # Parse callback
        parts = callback_data.split(":", 1)
        decision = parts[0]
        action_id = parts[1] if len(parts) > 1 else ""

        is_approved = decision == "approve"
        status_text = "APPROVED" if is_approved else "REJECTED"

        conn = get_raw_connection()
        cursor = conn.cursor()
        action_record = None

        try:
            cursor.execute("SELECT * FROM action_requests WHERE id = ?;", (action_id,))
            action_record = cursor.fetchone()

            if not action_record:
                return {"status": "ERROR", "message": f"Action {action_id} not found."}

            if action_record["status"] != "PENDING":
                return {
                    "status": "ALREADY_RESOLVED",
                    "current_status": action_record["status"],
                    "message": f"Action already resolved as {action_record['status']}.",
                }

            cursor.execute("""
                UPDATE action_requests
                SET status = ?, resolved_by = ?, resolved_at = CURRENT_TIMESTAMP
                WHERE id = ?;
            """, (status_text, f"telegram_{user_id}", action_id))
            conn.commit()
        finally:
            conn.close()

        # Update Telegram message if bot is configured
        if self.is_configured and message_id and (chat_id or self.chat_id):
            target_chat = chat_id or self.chat_id
            icon = "✅" if is_approved else "❌"
            edit_text = (
                f"{icon} <b>ACTION GATE RESOLVED: {status_text}</b>\n\n"
                f"<b>Action:</b> {action_record['title']}\n"
                f"<b>ID:</b> <code>{action_id}</code>\n"
                f"<b>Resolved by:</b> Founder (ID: {user_id})\n"
                f"<b>Timestamp:</b> {datetime.utcnow().isoformat()}Z"
            )
            async with httpx.AsyncClient(timeout=10.0) as client:
                try:
                    await client.post(f"{self.base_url}/editMessageText", json={
                        "chat_id": target_chat,
                        "message_id": message_id,
                        "text": edit_text,
                        "parse_mode": "HTML",
                    })
                    await client.post(f"{self.base_url}/answerCallbackQuery", json={
                        "callback_query_id": callback_query_id,
                        "text": f"Action {status_text}!",
                    })
                except Exception as e:
                    logger.error(f"Failed to update Telegram message on callback: {e}")

        return {
            "status": "SUCCESS",
            "action_id": action_id,
            "resolution": status_text,
            "resolved_by": user_id,
        }

    async def handle_command(self, command_text: str, user_id: str) -> str:
        """Processes Telegram text commands (/status, /pause, /resume, /kill, /help)."""
        cmd = command_text.strip().lower().split()[0]

        if cmd in ("/status", "/health"):
            conn = get_raw_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT SUM(cost_usd) as total_cost, COUNT(*) as total_runs FROM token_ledger;")
            stats = cursor.fetchone()
            conn.close()

            cost = stats["total_cost"] or 0.0
            runs = stats["total_runs"] or 0

            return (
                f"🤖 <b>AIOS STATUS REPORT</b>\n"
                f"━━━━━━━━━━━━━━━━━━\n"
                f"• <b>System Mode:</b> <code>{settings.AIOS_MODE}</code>\n"
                f"• <b>Version:</b> <code>{settings.APP_VERSION}</code>\n"
                f"• <b>Total Cost:</b> ${cost:.4f} USD\n"
                f"• <b>Total Invocations:</b> {runs}\n"
                f"• <b>Monthly Budget:</b> €{settings.BUDGET_EUR_MONTHLY:.2f}\n"
            )

        elif cmd == "/pause":
            settings.AIOS_MODE = "PAUSED"
            return "⏸️ <b>AIOS PAUSED</b>: All agent runs and workflows are now suspended."

        elif cmd == "/resume":
            settings.AIOS_MODE = "RUNNING"
            return "▶️ <b>AIOS RESUMED</b>: System active and accepting tasks."

        elif cmd == "/kill":
            settings.AIOS_MODE = "DISABLED"
            return "🛑 <b>EMERGENCY KILL-SWITCH ENGAGED</b>: AIOS fully disabled."

        elif cmd == "/help":
            return (
                "<b>AIOS Bot Commands:</b>\n"
                "/status - Health, cost, and active mode\n"
                "/pause - Suspend all agent runs\n"
                "/resume - Re-enable agent runs\n"
                "/kill - Immediate emergency shutoff\n"
                "/help - Show this guide"
            )

        return f"Unknown command: <code>{cmd}</code>. Type /help for available commands."

    async def poll_updates_once(self, offset: int = 0) -> Tuple[int, List[Dict[str, Any]]]:
        """Polls Telegram for new updates and processes commands or callback queries."""
        if not self.is_configured:
            return offset, []

        url = f"{self.base_url}/getUpdates"
        params = {"offset": offset, "timeout": 2}
        processed = []

        async with httpx.AsyncClient(timeout=10.0) as client:
            try:
                res = await client.get(url, params=params)
                if res.status_code != 200:
                    return offset, []

                updates = res.json().get("result", [])
                max_update_id = offset

                for u in updates:
                    update_id = u["update_id"]
                    if update_id >= max_update_id:
                        max_update_id = update_id + 1

                    # Handle Callback Query (Inline Button Click)
                    if "callback_query" in u:
                        cb = u["callback_query"]
                        res_cb = await self.handle_callback_query(
                            callback_query_id=cb["id"],
                            callback_data=cb.get("data", ""),
                            user_id=str(cb.get("from", {}).get("id", "")),
                            message_id=cb.get("message", {}).get("message_id"),
                            chat_id=str(cb.get("message", {}).get("chat", {}).get("id", "")),
                        )
                        processed.append(res_cb)

                    # Handle Text Message Command
                    elif "message" in u and "text" in u["message"]:
                        msg = u["message"]
                        text = msg["text"]
                        user_id = str(msg.get("from", {}).get("id", ""))
                        chat_id = str(msg.get("chat", {}).get("id", ""))

                        if text.startswith("/"):
                            reply = await self.handle_command(text, user_id)
                            await self.send_notification(reply)
                            processed.append({"command": text, "reply": reply})

                return max_update_id, processed
            except Exception as e:
                logger.error(f"Error polling Telegram updates: {e}")
                return offset, []
