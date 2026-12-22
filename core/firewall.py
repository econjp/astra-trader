"""
Deterministic Risk Firewall for AstraTrader.
Protects capital with non-negotiable mathematical checks before any trade execution.
"""

from __future__ import annotations
from typing import Optional, Tuple
from pydantic import BaseModel, Field
from config.settings import settings


class TradeDecision(BaseModel):
    action: str = Field(description="'BUY', 'SELL', or 'HOLD'")
    symbol: str = Field(description="Trading symbol, e.g. 'BTC-USD' or 'XAU-USD'")
    confidence: float = Field(default=0.5, description="Confidence score 0.0 to 1.0")
    entry_price: Optional[float] = Field(default=None, description="Proposed entry price")
    stop_loss: Optional[float] = Field(default=None, description="Mandatory protective stop loss")
    take_profit: Optional[float] = Field(default=None, description="Target take profit price")
    suggested_size_usd: Optional[float] = Field(default=None, description="Position size in USD")
    leverage: float = Field(default=1.0, description="Requested leverage")
    rationale: str = Field(default="", description="Core reason for the decision")


class AccountState(BaseModel):
    total_equity: float
    free_cash: float
    used_margin: float
    realized_pnl_today: float
    unrealized_pnl: float
    open_positions_count: int


class RiskFirewall:
    """
    Deterministic rule enforcer.
    No trade passes unless every single mathematical guardrail is satisfied.
    """

    @staticmethod
    def validate(decision: TradeDecision, account: AccountState) -> Tuple[bool, str, Optional[float]]:
        """
        Validates proposed trade against hard rules.
        Returns: (is_valid: bool, rejection_reason: str, approved_size_usd: float)
        """
        # 1. HOLD requires no execution
        if decision.action.upper() == "HOLD":
            return False, "HOLD action selected by model", None

        # 2. Check Action validity
        if decision.action.upper() not in ["BUY", "SELL"]:
            return False, f"Invalid action: {decision.action}", None

        # 3. Daily Loss Circuit Breaker
        if account.realized_pnl_today <= -abs(settings.max_daily_loss_usd):
            return False, f"CIRCUIT BREAKER: Daily loss limit hit (-${abs(account.realized_pnl_today):.2f})", None

        # 4. Mandatory Stop Loss Check
        if not decision.stop_loss or decision.stop_loss <= 0:
            return False, "REJECTED: Stop Loss is strictly mandatory on all orders", None

        if not decision.entry_price or decision.entry_price <= 0:
            return False, "REJECTED: Entry price must be strictly positive", None

        # 5. Stop Loss Direction Check
        if decision.action.upper() == "BUY" and decision.stop_loss >= decision.entry_price:
            return False, f"REJECTED: Long SL ({decision.stop_loss}) must be below Entry ({decision.entry_price})", None

        if decision.action.upper() == "SELL" and decision.stop_loss <= decision.entry_price:
            return False, f"REJECTED: Short SL ({decision.stop_loss}) must be above Entry ({decision.entry_price})", None

        # 6. Minimum Risk-Reward Ratio (Min 2:1)
        if decision.take_profit and decision.take_profit > 0:
            risk = abs(decision.entry_price - decision.stop_loss)
            reward = abs(decision.take_profit - decision.entry_price)
            rr_ratio = reward / risk if risk > 0 else 0
            if rr_ratio < settings.min_risk_reward_ratio:
                return False, f"REJECTED: R:R ratio {rr_ratio:.2f} is below minimum {settings.min_risk_reward_ratio}:1", None

        # 7. Sizing & Max Risk Per Trade Check
        # Max risk allowed in USD (e.g. 1.5% of equity = $52.50 on $3,500)
        max_risk_allowed_usd = account.total_equity * settings.max_risk_per_trade_pct
        stop_distance_pct = abs(decision.entry_price - decision.stop_loss) / decision.entry_price

        if stop_distance_pct <= 0.0005:
            return False, "REJECTED: Stop loss too close (< 0.05% distance, noise risk)", None

        # Max position size dictated by stop distance: Size = Risk / Distance%
        safe_position_size_usd = max_risk_allowed_usd / stop_distance_pct

        # Cap by maximum allowable leverage
        max_position_by_leverage = account.free_cash * settings.max_leverage
        approved_size_usd = min(safe_position_size_usd, max_position_by_leverage)

        if decision.suggested_size_usd and decision.suggested_size_usd > 0:
            approved_size_usd = min(approved_size_usd, decision.suggested_size_usd)

        # Ensure approved size does not exceed free cash * max_leverage
        if approved_size_usd < 25.0:
            return False, f"REJECTED: Calculated position size (${approved_size_usd:.2f}) too small for execution", None

        return True, "PASSED: All risk firewall guardrails approved", round(approved_size_usd, 2)
