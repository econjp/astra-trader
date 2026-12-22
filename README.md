# AstraTrader (Real-Time 24/7 Agentic Trading Daemon)

An autonomous, production-ready trading system engineered for dedicated server deployment (Linux VPS, dedicated Linux VPS, [redacted], or local workstation). Inspired by prop-style agentic setups, AstraTrader continuously monitors live 1-minute order flow and microstructure for **Bitcoin (`BTC-USD`)** and **Gold (`XAU-USD`)**.

```mermaid
flowchart TD
    Market["Live 1-Minute Feeds\n(Binance / Coinbase REST)"] --> FastTrigger["Stage 1: Local Microstructure Engine (< 5ms, 0 €)\n(Wick absorption ≥ 35%, volume expansion)"]
    FastTrigger --> Condition{"Liquidity Setup Active?"}
    Condition -->|No (98% of time)| Sleep["Sleep 60s\n(CPU < 0.5%, zero API cost)"]
    Condition -->|Yes (2-5x / day)| AI["Stage 2: Agentic LLM Reasoning\n(Configurable LLM Reasoning Client)"]
    AI --> Order["Structured Trade Decision JSON"]
    Order --> Firewall{"Deterministic Risk Firewall\n• Mandatory Stop Loss\n• Max 1.5% capital risk\n• Circuit breaker -$150\n• Min 2:1 R:R"}
    Firewall -->|Passed| Broker["Broker Execution\n(SQLite Paper Broker / Lighter DEX)"]
    Firewall -->|Blocked| Alert["Log rejection & notify"]
    Broker --> Telegram["Push Alert to Phone (Telegram)"]
```

---

## Key Features

1. **Two-Stage Trigger (Zero Waste API Calls)**:
   - Evaluates candle microstructure, wick ratios, and volume expansion locally every 60 seconds without calling any LLM.
   - Only invokes the AI reasoning engine when a high-conviction structural setup occurs.
   - Reduces monthly API costs from >$100 to **<$2/month**.
2. **Deterministic Risk Firewall**:
   - Hardcoded mathematical constraints that completely override the LLM.
   - Guaranteed stop-loss on 100% of trades.
   - Sizing strictly capped at 1.5% equity risk per trade.
   - Hard circuit breaker at -$150 daily drawdown.
3. **Multi-Asset Coverage**:
   - Live tick/1m candles for `BTC-USD` and `XAU-USD` (Gold proxy).
4. **Server Daemon & Systemd Ready**:
   - Can run indefinitely under `systemd` on any Linux server or Mac Mini.
   - Auto-restarts within 5 seconds if interrupted.

---

## Quick Start (Local Dry Run)

1. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```
2. **Configure environment**:
   ```bash
   cp config/.env.example config/.env
   # Edit config/.env with your GEMINI_API_KEY and TELEGRAM settings
   ```
3. **Run a single diagnostic test sweep**:
   ```bash
   python -m core.daemon --run-once
   ```
4. **Run continuously 24/7**:
   ```bash
   python -m core.daemon
   ```

---

## Server Deployment (Ubuntu / Linux VPS)

1. Clone or copy the `AstraTrader` folder to your server:
   ```bash
   scp -r AstraTrader user@your-server-ip:/home/user/
   ```
2. Run the automated installer:
   ```bash
   cd /home/user/AstraTrader
   chmod +x deploy/setup_server.sh
   ./deploy/setup_server.sh
   ```
3. Monitor logs in real time:
   ```bash
   journalctl -u astra-trader -f
   ```
