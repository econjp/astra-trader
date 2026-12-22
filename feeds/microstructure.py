"""
Microstructure Analysis & Fast Trigger Engine for AstraTrader.
Runs locally in < 5ms. Detects candle wick absorption and volume anomalies.
Only signals of significance trigger the second-stage LLM evaluation.
"""

from __future__ import annotations
from typing import List, Optional
from pydantic import BaseModel
from feeds.market_feed import Candle


class MicrostructureSignal(BaseModel):
    symbol: str
    is_setup_active: bool
    setup_type: str  # 'BULLISH_ABSORPTION', 'BEARISH_EXHAUSTION', 'NONE'
    latest_price: float
    wick_ratio: float
    volume_expansion_ratio: float
    estimated_delta: float
    summary: str


class MicrostructureAnalyzer:
    """
    Evaluates 1-minute candle series for immediate liquidity absorption.
    """

    @staticmethod
    def analyze(candles: List[Candle]) -> MicrostructureSignal:
        if not candles or len(candles) < 5:
            return MicrostructureSignal(
                symbol="UNKNOWN",
                is_setup_active=False,
                setup_type="NONE",
                latest_price=0.0,
                wick_ratio=0.0,
                volume_expansion_ratio=1.0,
                estimated_delta=0.0,
                summary="Insufficient candle data"
            )

        latest = candles[-1]
        symbol = latest.symbol
        high = latest.high
        low = latest.low
        open_p = latest.open
        close = latest.close
        vol = latest.volume

        total_range = high - low
        if total_range <= 0.0001:
            total_range = 0.0001

        # Calculate wicks
        body_top = max(open_p, close)
        body_bottom = min(open_p, close)
        upper_wick = high - body_top
        lower_wick = body_bottom - low

        upper_wick_ratio = upper_wick / total_range
        lower_wick_ratio = lower_wick / total_range

        # Volume expansion against previous 15 bars
        prev_vols = [c.volume for c in candles[-16:-1]] if len(candles) >= 16 else [c.volume for c in candles[:-1]]
        avg_vol = sum(prev_vols) / len(prev_vols) if prev_vols else vol
        vol_expansion = vol / avg_vol if avg_vol > 0 else 1.0

        # Estimated bar volume delta
        bar_delta = vol * ((2 * close - high - low) / total_range)

        # Baseline trend context (SMA-15 slope)
        prev_closes = [c.close for c in candles[-16:-1]] if len(candles) >= 16 else [c.close for c in candles[:-1]]
        sma_15 = sum(prev_closes) / len(prev_closes) if prev_closes else close
        distance_from_sma = (close - sma_15) / sma_15

        # Trigger logic:
        # Bullish Absorption: Lower wick >= 35% with elevated volume.
        # Guard: In extreme cascade downtrends (price > 1.2% below 15m SMA), require higher absorption (>= 45% wick)
        min_lower_wick = 0.45 if distance_from_sma < -0.012 else 0.35
        is_bullish = lower_wick_ratio >= min_lower_wick and (vol_expansion >= 1.25 or bar_delta > 0)

        # Bearish Exhaustion: Upper wick >= 35% with elevated volume
        min_upper_wick = 0.45 if distance_from_sma > 0.012 else 0.35
        is_bearish = upper_wick_ratio >= min_upper_wick and (vol_expansion >= 1.25 or bar_delta < 0)

        if is_bullish:
            return MicrostructureSignal(
                symbol=symbol,
                is_setup_active=True,
                setup_type="BULLISH_ABSORPTION",
                latest_price=close,
                wick_ratio=round(lower_wick_ratio, 3),
                volume_expansion_ratio=round(vol_expansion, 2),
                estimated_delta=round(bar_delta, 2),
                summary=f"Bullish wick absorption ({lower_wick_ratio:.1%}) with {vol_expansion:.1f}x volume expansion"
            )
        elif is_bearish:
            return MicrostructureSignal(
                symbol=symbol,
                is_setup_active=True,
                setup_type="BEARISH_EXHAUSTION",
                latest_price=close,
                wick_ratio=round(upper_wick_ratio, 3),
                volume_expansion_ratio=round(vol_expansion, 2),
                estimated_delta=round(bar_delta, 2),
                summary=f"Bearish wick rejection ({upper_wick_ratio:.1%}) with {vol_expansion:.1f}x volume expansion"
            )
        else:
            return MicrostructureSignal(
                symbol=symbol,
                is_setup_active=False,
                setup_type="NONE",
                latest_price=close,
                wick_ratio=round(max(lower_wick_ratio, upper_wick_ratio), 3),
                volume_expansion_ratio=round(vol_expansion, 2),
                estimated_delta=round(bar_delta, 2),
                summary="Normal order flow, no structural wick absorption"
            )
