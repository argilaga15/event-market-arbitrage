from __future__ import annotations

import unittest
from decimal import Decimal

from polymarket_bot.config import Settings
from polymarket_bot.discovery import _market_pair_from_gamma


def settings(**overrides) -> Settings:
    values = dict(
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
        markets=[],
        gamma_host="https://gamma-api.polymarket.com",
        auto_discover_markets=True,
        auto_discover_limit=50,
        auto_discover_query=None,
        auto_discover_slug_contains=None,
        auto_discover_category=None,
        auto_discover_min_liquidity=Decimal("1000"),
        auto_discover_min_volume=Decimal("1000"),
        auto_discover_max_spread=Decimal("0.05"),
        auto_discover_include_neg_risk=True,
        dislocation_threshold=Decimal("0.015"),
        order_size_shares=Decimal("5"),
        max_order_price_slippage=Decimal("0.003"),
        min_seconds_between_trades=0,
        max_trades_per_market=3,
        order_type="FAK",
    )
    values.update(overrides)
    return Settings(**values)


class DiscoveryTests(unittest.TestCase):
    def test_builds_pair_from_gamma_market(self) -> None:
        pair = _market_pair_from_gamma(
            {
                "slug": "btc-up",
                "active": True,
                "closed": False,
                "funded": True,
                "liquidityNum": "5000",
                "volumeNum": "10000",
                "spread": "0.02",
                "outcomes": '["Yes","No"]',
                "clobTokenIds": '["yes-token","no-token"]',
                "orderPriceMinTickSize": "0.001",
                "negRisk": False,
            },
            settings(),
        )

        self.assertIsNotNone(pair)
        assert pair is not None
        self.assertEqual(pair.name, "btc-up")
        self.assertEqual(pair.yes_asset_id, "yes-token")
        self.assertEqual(pair.no_asset_id, "no-token")
        self.assertEqual(pair.tick_size, "0.001")

    def test_accepts_non_yes_no_binary_outcomes(self) -> None:
        pair = _market_pair_from_gamma(
            {
                "slug": "btc-up-or-down",
                "active": True,
                "closed": False,
                "liquidityNum": "5000",
                "volumeNum": "10000",
                "spread": "0.02",
                "outcomes": '["Up","Down"]',
                "clobTokenIds": '["up-token","down-token"]',
            },
            settings(),
        )

        self.assertIsNotNone(pair)

    def test_filters_wide_spread(self) -> None:
        pair = _market_pair_from_gamma(
            {
                "slug": "wide",
                "active": True,
                "closed": False,
                "funded": True,
                "liquidityNum": "5000",
                "volumeNum": "10000",
                "spread": "0.20",
                "outcomes": ["Yes", "No"],
                "clobTokenIds": ["yes-token", "no-token"],
            },
            settings(),
        )

        self.assertIsNone(pair)


if __name__ == "__main__":
    unittest.main()
