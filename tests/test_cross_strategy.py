from __future__ import annotations

import unittest
from decimal import Decimal

from polymarket_bot.basket_strategy import BasketArbitrageStrategy
from polymarket_bot.cross_config import CrossMarket, CrossSettings, _parse_cross_markets
from polymarket_bot.cross_models import VenueQuote
from polymarket_bot.cross_strategy import CrossVenueArbitrageStrategy


def settings(**overrides) -> CrossSettings:
    values = dict(
        dry_run=True,
        poll_interval_seconds=2,
        arbitrage_threshold=Decimal("0.02"),
        order_size=Decimal("5"),
        basket_enabled=False,
        basket_min_legs=2,
        basket_min_total_edge=Decimal("0.04"),
        basket_max_legs=10,
        basket_size_multiplier=Decimal("1"),
        basket_cooldown_seconds=0,
        max_trades_per_market=3,
        min_seconds_between_trades=0,
        polymarket_host="https://clob.polymarket.com",
        polymarket_private_key=None,
        polymarket_api_key=None,
        polymarket_api_secret=None,
        polymarket_api_passphrase=None,
        polymarket_funder=None,
        polymarket_signature_type=0,
        polymarket_chain_id=137,
        polymarket_order_type="FAK",
        kalshi_host="https://api.elections.kalshi.com/trade-api/v2",
        kalshi_key_id=None,
        kalshi_private_key_path=None,
        kalshi_private_key_pem=None,
        kalshi_orders_path="/portfolio/events/orders",
        discord_webhook_url=None,
        markets=[],
        auto_eth_hourly=False,
        auto_eth_hourly_hours_ahead=2,
        auto_eth_hourly_max_markets=20,
        auto_eth_hourly_threshold_tolerance=Decimal("0.01"),
        polymarket_gamma_host="https://gamma-api.polymarket.com",
    )
    values.update(overrides)
    return CrossSettings(**values)


class CrossStrategyTests(unittest.TestCase):
    def test_detects_buy_polymarket_sell_kalshi(self) -> None:
        market = CrossMarket("m", "pm-yes", "K-TICKER")
        signal = CrossVenueArbitrageStrategy(settings()).evaluate(
            market,
            VenueQuote("polymarket", "pm-yes", bid=Decimal("0.51"), ask=Decimal("0.52")),
            VenueQuote("kalshi", "K-TICKER", bid=Decimal("0.56"), ask=Decimal("0.57")),
        )

        self.assertIsNotNone(signal)
        assert signal is not None
        self.assertEqual(signal.kind, "BUY_POLYMARKET_SELL_KALSHI")
        self.assertEqual(signal.edge, Decimal("0.04"))

    def test_detects_buy_kalshi_sell_polymarket(self) -> None:
        market = CrossMarket("m", "pm-yes", "K-TICKER")
        signal = CrossVenueArbitrageStrategy(settings()).evaluate(
            market,
            VenueQuote("polymarket", "pm-yes", bid=Decimal("0.60"), ask=Decimal("0.61")),
            VenueQuote("kalshi", "K-TICKER", bid=Decimal("0.54"), ask=Decimal("0.56")),
        )

        self.assertIsNotNone(signal)
        assert signal is not None
        self.assertEqual(signal.kind, "BUY_KALSHI_SELL_POLYMARKET")
        self.assertEqual(signal.edge, Decimal("0.04"))

    def test_ignores_below_threshold(self) -> None:
        market = CrossMarket("m", "pm-yes", "K-TICKER")
        signal = CrossVenueArbitrageStrategy(settings()).evaluate(
            market,
            VenueQuote("polymarket", "pm-yes", bid=Decimal("0.53"), ask=Decimal("0.54")),
            VenueQuote("kalshi", "K-TICKER", bid=Decimal("0.55"), ask=Decimal("0.56")),
        )

        self.assertIsNone(signal)

    def test_parses_cross_market_mapping(self) -> None:
        markets = _parse_cross_markets("election:123:KX-2026:0.001:true")

        self.assertEqual(len(markets), 1)
        self.assertEqual(markets[0].polymarket_yes_asset_id, "123")
        self.assertEqual(markets[0].kalshi_ticker, "KX-2026")
        self.assertTrue(markets[0].kalshi_inverted)

    def test_builds_basket_from_multiple_signals(self) -> None:
        strategy = CrossVenueArbitrageStrategy(settings())
        market_one = CrossMarket("m1", "pm-1", "K-1")
        market_two = CrossMarket("m2", "pm-2", "K-2")
        signals = [
            strategy.evaluate(
                market_one,
                VenueQuote("polymarket", "pm-1", bid=Decimal("0.50"), ask=Decimal("0.51")),
                VenueQuote("kalshi", "K-1", bid=Decimal("0.55"), ask=Decimal("0.56")),
            ),
            strategy.evaluate(
                market_two,
                VenueQuote("polymarket", "pm-2", bid=Decimal("0.60"), ask=Decimal("0.61")),
                VenueQuote("kalshi", "K-2", bid=Decimal("0.54"), ask=Decimal("0.57")),
            ),
        ]

        basket = BasketArbitrageStrategy(
            settings(basket_enabled=True, basket_min_total_edge=Decimal("0.07"))
        ).evaluate([signal for signal in signals if signal is not None])

        self.assertIsNotNone(basket)
        assert basket is not None
        self.assertEqual(len(basket.signals), 2)
        self.assertEqual(basket.total_edge, Decimal("0.07"))
        self.assertEqual(len(basket.intents), 4)


if __name__ == "__main__":
    unittest.main()
