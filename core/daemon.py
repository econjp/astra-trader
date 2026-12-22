"""
Main 24/7 Autonomous Daemon for AstraTrader.
Runs the continuous real-time loop, orchestrating feeds, microstructure analysis,
AI reasoning, deterministic firewall validation, and broker execution.
"""

from __future__ import annotations
import argparse
import sys
import time
from datetime import datetime
from config.settings import settings
from feeds.market_feed import MarketFeed
from feeds.microstructure import MicrostructureAnalyzer
from core.decision_engine import DecisionEngine
from core.firewall import RiskFirewall
from execution.paper_broker import PaperBroker
from alerts.telegram_notifier import TelegramNotifier


def print_banner():
    banner = """
    +===================================================================+
    |                     ASTRA TRADER DAEMON v1.0                      |
    |        Autonomous Agentic Real-Time Multi-Asset Engine            |
    +===================================================================+
    """
    print(banner)
    print(f"[*] Capital: ${settings.starting_capital_usd:,.2f} | Max Risk/Trade: {settings.max_risk_per_trade_pct:.1%}")
    print(f"[*] AI Provider: {settings.ai_provider} ({settings.ai_model_name})")
    print(f"[*] Monitored Symbols: {', '.join(settings.monitored_symbols)}")
    print(f"[*] Execution Mode: {settings.execution_mode.upper()} | Polling: {settings.loop_interval_seconds}s\n")


def execute_cycle(broker: PaperBroker, engine: DecisionEngine, notifier: TelegramNotifier):
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # 1. Fetch live market data
    btc_candles = MarketFeed.fetch_btc_1m_candles(limit=20)
    gold_data = MarketFeed.fetch_gold_price()

    latest_btc_price = btc_candles[-1].close if btc_candles else 0.0
    latest_gold_price = gold_data.get("price", 0.0)

    current_prices = {
        "BTC-USD": latest_btc_price,
        "XAU-USD": latest_gold_price
    }

    # 2. Check open positions against SL / TP
    closed_reports = broker.check_open_positions(current_prices)
    for report in closed_reports:
        print(f"[{now_str}] [CLOSED] {report}")
        notifier.notify_trade_closed(report)

    # 3. Retrieve current account state
    account = broker.get_account_state(current_prices)
    print(
        f"[{now_str}] Equity: ${account.total_equity:,.2f} | Cash: ${account.free_cash:,.2f} | "
        f"BTC: ${latest_btc_price:,.2f} | XAU: ${latest_gold_price:,.2f} | Open Pos: {account.open_positions_count}",
        end="\r"
    )

    # 4. Stage 1: Fast local microstructure analysis on BTC
    btc_signal = MicrostructureAnalyzer.analyze(btc_candles)

    # 5. Stage 2: If setup is active, trigger AI reasoning & Firewall
    if btc_signal.is_setup_active and account.open_positions_count < 2:
        print(f"\n[{now_str}] [SETUP DETECTED] {btc_signal.symbol} -> {btc_signal.summary}")
        
        # Consult Decision Engine
        decision = engine.evaluate(btc_signal, account)
        print(f"[{now_str}] [AI DECISION] {decision.action} ({decision.confidence:.0%}) | Rationale: {decision.rationale}")

        if decision.action in ["BUY", "SELL"]:
            # Run through Deterministic Risk Firewall
            is_valid, reason, approved_size = RiskFirewall.validate(decision, account)
            if is_valid:
                trade_id = broker.execute_order(decision, approved_size)
                print(f"[{now_str}] [FIREWALL OK] Trade #{trade_id} executed! Size: ${approved_size:,.2f}")
                notifier.notify_trade_opened(trade_id, decision, approved_size)
            else:
                print(f"[{now_str}] [FIREWALL BLOCKED] {reason}")
                if "CIRCUIT BREAKER" in reason:
                    notifier.notify_circuit_breaker(reason)


def main():
    parser = argparse.ArgumentParser(description="AstraTrader 24/7 Agentic Trading Daemon")
    parser.add_argument("--run-once", action="store_true", help="Execute single cycle and exit (for testing/cron)")
    args = parser.parse_args()

    print_banner()
    broker = PaperBroker()
    engine = DecisionEngine()
    notifier = TelegramNotifier()

    if args.run_once:
        print("[*] Running single diagnostic sweep...")
        execute_cycle(broker, engine, notifier)
        print("\n[*] Diagnostic sweep completed cleanly.")
        sys.exit(0)

    print("[*] Starting continuous 24/7 monitoring loop. Press Ctrl+C to stop.")
    try:
        while True:
            execute_cycle(broker, engine, notifier)
            time.sleep(settings.loop_interval_seconds)
    except KeyboardInterrupt:
        print("\n[*] AstraTrader daemon stopped gracefully by user.")
        sys.exit(0)


if __name__ == "__main__":
    main()
