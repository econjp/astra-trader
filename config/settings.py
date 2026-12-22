"""
AstraTrader Configuration and Risk Parameters.
Loads settings from environment variables with safe, defensive defaults.
"""

from __future__ import annotations
import os
from pathlib import Path
from pydantic import BaseModel, Field

# Determine Base Directory
BASE_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(exist_ok=True)

# Try loading .env if python-dotenv is available
try:
    from dotenv import load_dotenv
    env_path = BASE_DIR / "config" / ".env"
    if env_path.exists():
        load_dotenv(env_path)
    else:
        # Check root .env
        load_dotenv(BASE_DIR / ".env")
except ImportError:
    pass


class SystemSettings(BaseModel):
    # Operating Mode
    execution_mode: str = Field(default=os.getenv("EXECUTION_MODE", "paper"))
    ai_provider: str = Field(default=os.getenv("AI_PROVIDER", "gemini"))
    ai_model_name: str = Field(default=os.getenv("AI_MODEL_NAME", "gemini-1.5-flash"))
    
    # API Keys
    gemini_api_key: str = Field(default=os.getenv("GEMINI_API_KEY", ""))
    secondary_llm_api_key: str = Field(default=os.getenv("SECONDARY_LLM_API_KEY", ""))
    openai_api_key: str = Field(default=os.getenv("OPENAI_API_KEY", ""))
    
    # Telegram Notifications
    telegram_bot_token: str = Field(default=os.getenv("TELEGRAM_BOT_TOKEN", ""))
    telegram_chat_id: str = Field(default=os.getenv("TELEGRAM_CHAT_ID", ""))
    
    # Capital & Risk Parameters (Deterministic Guardrails)
    starting_capital_usd: float = Field(default=float(os.getenv("STARTING_CAPITAL_USD", "3500.0")))
    max_risk_per_trade_pct: float = Field(default=float(os.getenv("MAX_RISK_PER_TRADE_PCT", "0.015"))) # 1.5% max risk
    max_leverage: float = Field(default=float(os.getenv("MAX_LEVERAGE", "5.0"))) # 5x max hard cap
    max_daily_loss_usd: float = Field(default=float(os.getenv("MAX_DAILY_LOSS_USD", "150.0"))) # ~$150 daily circuit breaker
    min_risk_reward_ratio: float = 2.0 # Minimum 2:1 R:R
    
    # Microstructure & Loop Parameters
    loop_interval_seconds: int = Field(default=int(os.getenv("LOOP_INTERVAL_SECONDS", "60")))
    monitored_symbols: list[str] = ["BTC-USD", "XAU-USD"]
    
    # Database Path
    sqlite_db_path: Path = DATA_DIR / "astra_trades.sqlite"


settings = SystemSettings()
