"""
Unit Tests for AstraTrader Paper Broker and Microstructure Analyzer.
"""

import unittest
from feeds.market_feed import Candle
from feeds.microstructure import MicrostructureAnalyzer
from execution.paper_broker import PaperBroker
from core.firewall import TradeDecision


class TestBrokerAndMicrostructure(unittest.TestCase):
    def test_bullish_wick_absorption_detection(self):
        # Create candles where last candle has a 60% lower wick
        candles = []
        for i in range(15):
            candles.append(Candle(timestamp=i, open=100.0, high=102.0, low=99.0, close=101.0, volume=100.0, symbol="BTC-USD"))
        
        # Bullish absorption candle: Open 100, High 101, Low 95, Close 100.5, Volume 200 (2x vol)
        # Total range: 6.0 (95 to 101). Lower wick: 100.0 - 95.0 = 5.0 -> Wick ratio: 5/6 = 83.3%
        candles.append(Candle(timestamp=16, open=100.0, high=101.0, low=95.0, close=100.5, volume=200.0, symbol="BTC-USD"))

        signal = MicrostructureAnalyzer.analyze(candles)
        self.assertTrue(signal.is_setup_active)
        self.assertEqual(signal.setup_type, "BULLISH_ABSORPTION")
        self.assertGreaterEqual(signal.wick_ratio, 0.35)

    def test_paper_broker_order_execution_and_tp_closure(self):
        # Use in-memory SQLite
        broker = PaperBroker(db_path=":memory:")
        
        # Initial account state
        state = broker.get_account_state()
        self.assertEqual(state.total_equity, 3500.0)
        self.assertEqual(state.open_positions_count, 0)

        # Execute BUY order
        decision = TradeDecision(
            action="BUY",
            symbol="BTC-USD",
            entry_price=70000.0,
            stop_loss=69000.0,
            take_profit=73000.0,
            leverage=2.0,
            rationale="Test long"
        )
        trade_id = broker.execute_order(decision, approved_size_usd=1000.0)
        self.assertIsNotNone(trade_id)

        # State after execution
        state2 = broker.get_account_state({"BTC-USD": 70000.0})
        self.assertEqual(state2.open_positions_count, 1)

        # Price rallies to 73,500 (hits TP 73,000)
        closed = broker.check_open_positions({"BTC-USD": 73500.0})
        self.assertEqual(len(closed), 1)
        self.assertIn("CLOSED_TP", closed[0])

        # State after closure
        state3 = broker.get_account_state()
        self.assertEqual(state3.open_positions_count, 0)
        self.assertGreater(state3.total_equity, 3500.0) # Profit earned


if __name__ == "__main__":
    unittest.main()
