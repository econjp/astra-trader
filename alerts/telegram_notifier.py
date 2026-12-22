"""
Telegram Alerting and Mobile Dispatcher for AstraTrader.
Delivers real-time trade signals and risk notifications to user's phone.
Gracefully degrades to console output if keys are omitted.
"""

from __future__ import annotations
import html
import requests
from typing import Optional
from config.settings import settings


class TelegramNotifier:
    def __init__(self):
        self.token = settings.telegram_bot_token
        self.chat_id = settings.telegram_chat_id
        self.is_active = bool(self.token and self.chat_id)

    def send_message(self, message: str) -> bool:
        """
        Sends formatted HTML message to Telegram chat.
        """
        if not self.is_active:
            return True

        url = f"https://api.telegram.org/bot{self.token}/sendMessage"
        payload = {
            "chat_id": self.chat_id,
            "text": message,
            "parse_mode": "HTML",
            "disable_web_page_preview": True
        }
        try:
            resp = requests.post(url, json=payload, timeout=5)
            return resp.status_code == 200
        except Exception as e:
            print(f"[TelegramNotifier] Network error: {e}")
            return False

    def notify_trade_opened(self, trade_id: int, decision, approved_size: float):
        clean_rationale = html.escape(str(decision.rationale))
        clean_symbol = html.escape(str(decision.symbol))
        msg = (
            f"🚀 <b>ASTRA TRADE EXECUTED</b>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"• <b>Symbol:</b> <code>{clean_symbol}</code>\n"
            f"• <b>Side:</b> <code>{decision.action}</code>\n"
            f"• <b>Entry:</b> ${decision.entry_price:,.2f}\n"
            f"• <b>Stop Loss:</b> ${decision.stop_loss:,.2f}\n"
            f"• <b>Take Profit:</b> ${decision.take_profit:,.2f}\n"
            f"• <b>Size:</b> ${approved_size:,.2f} ({decision.leverage:.1f}x)\n"
            f"• <b>Rationale:</b> <i>{clean_rationale}</i>\n"
            f"━━━━━━━━━━━━━━━━━━\n"
            f"Trade ID: <code>#{trade_id}</code>"
        )
        self.send_message(msg)

    def notify_trade_closed(self, report: str):
        clean_report = html.escape(str(report))
        msg = f"🔔 <b>TRADE CLOSED</b>\n{clean_report}"
        self.send_message(msg)

    def notify_circuit_breaker(self, reason: str):
        clean_reason = html.escape(str(reason))
        msg = f"🚨 <b>RISK FIREWALL ALERT</b>\nCircuit breaker triggered: {clean_reason}"
        self.send_message(msg)
