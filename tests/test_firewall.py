"""
Unit Tests for AstraTrader Deterministic Risk Firewall.
Verifies that capital preservation rules cannot be broken under any circumstances.
"""

import unittest
from core.firewall import RiskFirewall, TradeDecision, AccountState


class TestRiskFirewall(unittest.TestCase):
    def setUp(self):
        self.account = AccountState(
            total_equity=3500.0,
            free_cash=3500.0,
            used_margin=0.0,
            realized_pnl_today=0.0,
            unrealized_pnl=0.0,
            open_positions_count=0
        )

    def test_reject_missing_stop_loss(self):
        decision = TradeDecision(
            action="BUY",
            symbol="BTC-USD",
            entry_price=70000.0,
            stop_loss=None, # Missing SL
            take_profit=75000.0
        )
        is_valid, reason, size = RiskFirewall.validate(decision, self.account)
        self.assertFalse(is_valid)
        self.assertIn("mandatory", reason.lower())

    def test_reject_wrong_side_stop_loss(self):
        # Long entry with SL above entry price
        decision = TradeDecision(
            action="BUY",
            symbol="BTC-USD",
            entry_price=70000.0,
            stop_loss=71000.0,
            take_profit=75000.0
        )
        is_valid, reason, size = RiskFirewall.validate(decision, self.account)
        self.assertFalse(is_valid)
        self.assertIn("must be below", reason.lower())

    def test_reject_substandard_risk_reward(self):
        # R:R is only 1:1 (Entry 70000, SL 69000 -> Risk 1000, TP 71000 -> Reward 1000)
        decision = TradeDecision(
            action="BUY",
            symbol="BTC-USD",
            entry_price=70000.0,
            stop_loss=69000.0,
            take_profit=71000.0
        )
        is_valid, reason, size = RiskFirewall.validate(decision, self.account)
        self.assertFalse(is_valid)
        self.assertIn("below minimum", reason.lower())

    def test_approve_valid_setup_with_sized_risk(self):
        # Valid setup: Entry 70000, SL 69300 (1% risk dist), TP 72100 (3% reward dist -> 3:1 R:R)
        decision = TradeDecision(
            action="BUY",
            symbol="BTC-USD",
            entry_price=70000.0,
            stop_loss=69300.0,
            take_profit=72100.0,
            suggested_size_usd=10000.0, # Attempting large size
            leverage=2.0
        )
        is_valid, reason, approved_size = RiskFirewall.validate(decision, self.account)
        self.assertTrue(is_valid)
        # Max risk allowed is 1.5% of 3500 = $52.50.
        # Stop distance is 1% (700/70000). Max size = 52.50 / 0.01 = $5,250.
        self.assertLessEqual(approved_size, 5250.0)
        self.assertIn("passed", reason.lower())

    def test_circuit_breaker_on_excessive_daily_loss(self):
        loss_account = AccountState(
            total_equity=3300.0,
            free_cash=3300.0,
            used_margin=0.0,
            realized_pnl_today=-160.0, # Exceeds $150 limit
            unrealized_pnl=0.0,
            open_positions_count=0
        )
        decision = TradeDecision(
            action="BUY",
            symbol="BTC-USD",
            entry_price=70000.0,
            stop_loss=69300.0,
            take_profit=72100.0
        )
        is_valid, reason, size = RiskFirewall.validate(decision, loss_account)
        self.assertFalse(is_valid)
        self.assertIn("circuit breaker", reason.lower())


if __name__ == "__main__":
    unittest.main()
