"""
SQLite-backed Paper Broker for AstraTrader.
Simulates realistic order execution with slippage (0.02%) and exchange fees (0.05%).
Persists account history and all trade records.
"""

from __future__ import annotations
import sqlite3
import time
from datetime import datetime, timezone
from typing import Dict, List, Optional
from config.settings import settings
from core.firewall import TradeDecision, AccountState


class PaperBroker:
    def __init__(self, db_path=None):
        self.db_path = str(db_path or settings.sqlite_db_path)
        self._is_memory = self.db_path == ":memory:"
        self._mem_conn = sqlite3.connect(":memory:") if self._is_memory else None
        self._init_db()

    def _get_connection(self):
        if self._is_memory:
            return self._mem_conn
        return sqlite3.connect(self.db_path)

    def _init_db(self):
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS account (
                    id INTEGER PRIMARY KEY,
                    starting_capital REAL,
                    current_equity REAL,
                    free_cash REAL,
                    used_margin REAL,
                    realized_pnl REAL,
                    last_updated TEXT
                )
            """)
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS trades (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT,
                    side TEXT,
                    size_usd REAL,
                    entry_price REAL,
                    stop_loss REAL,
                    take_profit REAL,
                    leverage REAL,
                    open_timestamp TEXT,
                    close_timestamp TEXT,
                    close_price REAL,
                    pnl_usd REAL,
                    status TEXT, -- 'OPEN', 'CLOSED_SL', 'CLOSED_TP', 'CLOSED_MANUAL'
                    rationale TEXT
                )
            """)
            conn.commit()

            cursor.execute("SELECT COUNT(*) FROM account")
            if cursor.fetchone()[0] == 0:
                now_iso = datetime.now(timezone.utc).isoformat()
                cursor.execute("""
                    INSERT INTO account (id, starting_capital, current_equity, free_cash, used_margin, realized_pnl, last_updated)
                    VALUES (1, ?, ?, ?, 0.0, 0.0, ?)
                """, (settings.starting_capital_usd, settings.starting_capital_usd, settings.starting_capital_usd, now_iso))
                conn.commit()
        finally:
            if not self._is_memory:
                conn.close()

    def get_account_state(self, current_prices: Optional[Dict[str, float]] = None) -> AccountState:
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT current_equity, free_cash, used_margin, realized_pnl FROM account WHERE id = 1")
            row = cursor.fetchone()
            curr_equity, free_cash, used_margin, realized_pnl = row

            cursor.execute("SELECT id, symbol, side, size_usd, entry_price FROM trades WHERE status = 'OPEN'")
            open_trades = cursor.fetchall()
            
            unrealized_pnl = 0.0
            if current_prices:
                for trade_id, symbol, side, size_usd, entry_price in open_trades:
                    current_p = current_prices.get(symbol)
                    if current_p and entry_price > 0:
                        qty = size_usd / entry_price
                        if side == "BUY":
                            trade_pnl = (current_p - entry_price) * qty
                        else:
                            trade_pnl = (entry_price - current_p) * qty
                        unrealized_pnl += trade_pnl

            total_equity = free_cash + used_margin + unrealized_pnl

            return AccountState(
                total_equity=round(total_equity, 2),
                free_cash=round(free_cash, 2),
                used_margin=round(used_margin, 2),
                realized_pnl_today=round(realized_pnl, 2),
                unrealized_pnl=round(unrealized_pnl, 2),
                open_positions_count=len(open_trades)
            )
        finally:
            if not self._is_memory:
                conn.close()

    def execute_order(self, decision: TradeDecision, approved_size_usd: float) -> Optional[int]:
        slippage_pct = 0.0002
        fee_pct = 0.0005
        
        if decision.action.upper() == "BUY":
            effective_entry = decision.entry_price * (1.0 + slippage_pct)
        else:
            effective_entry = decision.entry_price * (1.0 - slippage_pct)

        effective_entry = round(effective_entry, 2)
        fee_cost = round(approved_size_usd * fee_pct, 2)
        margin_required = round(approved_size_usd / decision.leverage, 2)

        now_iso = datetime.now(timezone.utc).isoformat()
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("SELECT free_cash, used_margin FROM account WHERE id = 1")
            free_cash, used_margin = cursor.fetchone()

            new_free = free_cash - margin_required - fee_cost
            new_margin = used_margin + margin_required

            cursor.execute("""
                UPDATE account
                SET free_cash = ?, used_margin = ?, last_updated = ?
                WHERE id = 1
            """, (new_free, new_margin, now_iso))

            cursor.execute("""
                INSERT INTO trades (symbol, side, size_usd, entry_price, stop_loss, take_profit, leverage, open_timestamp, status, rationale)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'OPEN', ?)
            """, (
                decision.symbol,
                decision.action.upper(),
                approved_size_usd,
                effective_entry,
                decision.stop_loss,
                decision.take_profit,
                decision.leverage,
                now_iso,
                decision.rationale
            ))
            trade_id = cursor.lastrowid
            conn.commit()
            return trade_id
        finally:
            if not self._is_memory:
                conn.close()

    def check_open_positions(self, current_prices: Dict[str, float]) -> List[str]:
        closed_reports = []
        conn = self._get_connection()
        try:
            cursor = conn.cursor()
            cursor.execute("""
                SELECT id, symbol, side, size_usd, entry_price, stop_loss, take_profit, leverage
                FROM trades
                WHERE status = 'OPEN'
            """)
            open_trades = cursor.fetchall()

            for trade_id, symbol, side, size_usd, entry_price, stop_loss, take_profit, leverage in open_trades:
                current_p = current_prices.get(symbol)
                if not current_p:
                    continue

                qty = size_usd / entry_price
                margin = size_usd / leverage

                is_closed = False
                close_reason = ""
                close_price = current_p

                if side == "BUY" and current_p <= stop_loss:
                    is_closed = True
                    close_reason = "CLOSED_SL"
                    # Realistic gap execution: fills at min(stop_loss, current_p)
                    close_price = min(stop_loss, current_p)
                elif side == "SELL" and current_p >= stop_loss:
                    is_closed = True
                    close_reason = "CLOSED_SL"
                    # Realistic gap execution: fills at max(stop_loss, current_p)
                    close_price = max(stop_loss, current_p)
                elif side == "BUY" and take_profit and current_p >= take_profit:
                    is_closed = True
                    close_reason = "CLOSED_TP"
                    close_price = take_profit
                elif side == "SELL" and take_profit and current_p <= take_profit:
                    is_closed = True
                    close_reason = "CLOSED_TP"
                    close_price = take_profit

                if is_closed:
                    if side == "BUY":
                        pnl = (close_price - entry_price) * qty
                    else:
                        pnl = (entry_price - close_price) * qty

                    fee = size_usd * 0.0005
                    pnl -= fee
                    pnl = round(pnl, 2)

                    now_iso = datetime.now(timezone.utc).isoformat()
                    cursor.execute("""
                        UPDATE trades
                        SET status = ?, close_timestamp = ?, close_price = ?, pnl_usd = ?
                        WHERE id = ?
                    """, (close_reason, now_iso, close_price, pnl, trade_id))

                    cursor.execute("SELECT free_cash, used_margin, realized_pnl, current_equity FROM account WHERE id = 1")
                    free_cash, used_margin, realized_pnl, equity = cursor.fetchone()

                    new_free = free_cash + margin + pnl
                    new_margin = max(0.0, used_margin - margin)
                    new_realized = realized_pnl + pnl
                    new_equity = new_free + new_margin

                    cursor.execute("""
                        UPDATE account
                        SET free_cash = ?, used_margin = ?, realized_pnl = ?, current_equity = ?, last_updated = ?
                        WHERE id = 1
                    """, (new_free, new_margin, new_realized, new_equity, now_iso))
                    conn.commit()

                    report = f"Trade #{trade_id} {symbol} {side} {close_reason} @ {close_price:.2f} (PnL: ${pnl:+.2f})"
                    closed_reports.append(report)

            return closed_reports
        finally:
            if not self._is_memory:
                conn.close()
