"""
Agentic Decision Engine for AstraTrader.
Formats telemetry, prompts the AI model (Configurable LLM / Mock Fallback),
and enforces strict JSON response validation.
"""

from __future__ import annotations
import json
import os
from typing import Dict, Any, Optional
from config.settings import settings
from core.firewall import TradeDecision, AccountState
from feeds.microstructure import MicrostructureSignal

SYSTEM_PERSONA = """
You are 'Astra', an elite, highly disciplined proprietary trading agent specializing in BTC and Gold (XAU).
Your trading style: Selective, mean-reverting, capital-preservation oriented. You only enter when liquidity absorption confirms a clear edge.

NON-NEGOTIABLE RULES:
1. Always set a protective Stop Loss. Never propose an entry without a Stop Loss.
2. Aim for a minimum 2:1 Risk-to-Reward ratio (Take Profit distance >= 2x Stop distance).
3. If the signal lacks high conviction or market is noisy, respond with action 'HOLD'.
4. Respond ONLY with a valid JSON object matching the requested schema. No markdown formatting outside JSON.

JSON Schema:
{
  "action": "BUY" | "SELL" | "HOLD",
  "symbol": string,
  "confidence": float between 0.0 and 1.0,
  "entry_price": float,
  "stop_loss": float,
  "take_profit": float,
  "suggested_size_usd": float,
  "leverage": float between 1.0 and 5.0,
  "rationale": string
}
"""


class DecisionEngine:
    """
    Synthesizes market signal + account state into an actionable TradeDecision.
    """

    def __init__(self):
        self.provider = settings.ai_provider.lower()
        self._init_client()

    def _init_client(self):
        self.gemini_model = None
        if self.provider == "gemini" and settings.gemini_api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=settings.gemini_api_key)
                self.gemini_model = genai.GenerativeModel(
                    model_name=settings.ai_model_name,
                    system_instruction=SYSTEM_PERSONA
                )
            except Exception as e:
                print(f"[DecisionEngine] Failed to initialize Gemini API ({e}). Falling back to algorithmic engine.")

    def evaluate(
        self,
        signal: MicrostructureSignal,
        account: AccountState,
        additional_context: Optional[Dict[str, Any]] = None
    ) -> TradeDecision:
        """
        Prompts the AI or algorithmic fallback to make a trading decision.
        """
        # If no setup is active, save API tokens and immediately return HOLD
        if not signal.is_setup_active:
            return TradeDecision(
                action="HOLD",
                symbol=signal.symbol,
                confidence=0.0,
                rationale="Fast trigger: No microstructure setup active."
            )

        telemetry = {
            "symbol": signal.symbol,
            "current_price": signal.latest_price,
            "setup_type": signal.setup_type,
            "wick_ratio": signal.wick_ratio,
            "volume_expansion": signal.volume_expansion_ratio,
            "estimated_delta": signal.estimated_delta,
            "account_equity": account.total_equity,
            "account_free_cash": account.free_cash,
            "open_positions": account.open_positions_count,
            "realized_pnl_today": account.realized_pnl_today,
            "additional_context": additional_context or {}
        }

        # Try Gemini API if available
        if self.gemini_model:
            try:
                prompt_text = f"Live Market Telemetry:\n{json.dumps(telemetry, indent=2)}\n\nGenerate trading decision JSON:"
                response = self.gemini_model.generate_content(prompt_text)
                text = response.text.strip()
                if "```json" in text:
                    text = text.split("```json")[1].split("```")[0].strip()
                elif "```" in text:
                    text = text.split("```")[1].split("```")[0].strip()
                
                parsed = json.loads(text)
                return TradeDecision(**parsed)
            except Exception as e:
                print(f"[DecisionEngine] LLM invocation error: {e}. Falling back to deterministic rules.")

        # Algorithmic fallback (High-precision institutional logic)
        return self._algorithmic_decision(signal, account)

    def _algorithmic_decision(self, signal: MicrostructureSignal, account: AccountState) -> TradeDecision:
        price = signal.latest_price
        if signal.setup_type == "BULLISH_ABSORPTION":
            # 0.8% stop distance, 2.0% take profit (2.5:1 R:R)
            sl = round(price * 0.992, 2)
            tp = round(price * 1.020, 2)
            # Size for 1.5% risk
            risk_usd = account.total_equity * settings.max_risk_per_trade_pct
            size_usd = risk_usd / 0.008
            size_usd = min(size_usd, account.free_cash * 3.0) # 3x leverage max

            return TradeDecision(
                action="BUY",
                symbol=signal.symbol,
                confidence=0.82,
                entry_price=price,
                stop_loss=sl,
                take_profit=tp,
                suggested_size_usd=round(size_usd, 2),
                leverage=2.5,
                rationale=f"Algorithmic Astra trigger: Bullish absorption ({signal.wick_ratio:.1%} lower wick) with {signal.volume_expansion_ratio:.1f}x volume."
            )
        elif signal.setup_type == "BEARISH_EXHAUSTION":
            sl = round(price * 1.008, 2)
            tp = round(price * 0.980, 2)
            risk_usd = account.total_equity * settings.max_risk_per_trade_pct
            size_usd = risk_usd / 0.008
            size_usd = min(size_usd, account.free_cash * 3.0)

            return TradeDecision(
                action="SELL",
                symbol=signal.symbol,
                confidence=0.78,
                entry_price=price,
                stop_loss=sl,
                take_profit=tp,
                suggested_size_usd=round(size_usd, 2),
                leverage=2.5,
                rationale=f"Algorithmic Astra trigger: Bearish exhaustion ({signal.wick_ratio:.1%} upper wick) with {signal.volume_expansion_ratio:.1f}x volume."
            )

        return TradeDecision(action="HOLD", symbol=signal.symbol, confidence=0.0, rationale="No pattern alignment.")
