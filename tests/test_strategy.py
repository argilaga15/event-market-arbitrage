from __future__ import annotations

import unittest
from decimal import Decimal

from polymarket_bot.config import MarketPair, Settings
from polymarket_bot.orderbook import OrderBookStore
from polymarket_bot.strategy import ThresholdStrategy


def settings(market: MarketPair) -> Settings:
    return Settings(
        dry_run=True,
        clob_host="https://clob.polymarket.com",
        ws_url="wss://ws-subscriptions-clob.polymarket.com/ws/market",
        chain_id=137,
        private_key=None,
        api_key=None,
        api_secret=None,
        api_passphrase=None,
        funder=None,
        signature_type=0,
        discord_webhook_url=None,
        markets=[market],
        gamma_host="https://gamma-api.polymarket.com",
        auto_discover_markets=True,
        auto_discover_limit=50,
        auto_discover_query=None,
        auto_discover_slug_contains=None,
        auto_discover_category=None,
        auto_discover_min_liquidity=Decimal("0"),
        auto_discover_min_volume=Decimal("0"),
        auto_discover_max_spread=Decimal("1"),
        auto_discover_include_neg_risk=True,
        dislocation_threshold=Decimal("0.015"),
        order_size_shares=Decimal("5"),
        max_order_price_slippage=Decimal("0.003"),
        min_seconds_between_trades=0,
        max_trades_per_market=3,
        order_type="FAK",
    )


class StrategyTests(unittest.TestCase):
    def test_buy_both_when_asks_sum_below_one(self) -> None:
        market = MarketPair("m", "yes", "no")
        books = OrderBookStore()
        books.get("yes").apply_best("0.47", "0.48")
        books.get("no").apply_best("0.49", "0.50")

        signal = ThresholdStrategy(settings(market)).evaluate(books, market)

        self.assertIsNotNone(signal)
        assert signal is not None
        self.assertEqual(signal.kind, "BUY_BOTH")
        self.assertEqual(signal.edge, Decimal("0.02"))

    def test_sell_both_when_bids_sum_above_one(self) -> None:
        market = MarketPair("m", "yes", "no")
        books = OrderBookStore()
        books.get("yes").apply_best("0.52", "0.53")
        books.get("no").apply_best("0.50", "0.51")

        signal = ThresholdStrategy(settings(market)).evaluate(books, market)

        self.assertIsNotNone(signal)
        assert signal is not None
        self.assertEqual(signal.kind, "SELL_BOTH")
        self.assertEqual(signal.edge, Decimal("0.02"))

    def test_ignores_small_edges(self) -> None:
        market = MarketPair("m", "yes", "no")
        books = OrderBookStore()
        books.get("yes").apply_best("0.49", "0.495")
        books.get("no").apply_best("0.49", "0.495")

        signal = ThresholdStrategy(settings(market)).evaluate(books, market)

        self.assertIsNone(signal)


if __name__ == "__main__":
    unittest.main()
