from __future__ import annotations

import unittest
from datetime import datetime, timezone
from decimal import Decimal

from polymarket_bot.cross_discovery import (
    _kalshi_effective_threshold,
    _polymarket_threshold,
    polymarket_eth_above_slug,
)


class CrossDiscoveryTests(unittest.TestCase):
    def test_builds_polymarket_eth_hourly_slug(self) -> None:
        close_time = datetime(2026, 5, 25, 20, 0, tzinfo=timezone.utc)

        self.assertEqual(
            polymarket_eth_above_slug(close_time),
            "ethereum-above-on-may-25-2026-4pm-et",
        )

    def test_normalizes_kalshi_floor_strike(self) -> None:
        self.assertEqual(_kalshi_effective_threshold("2839.99"), Decimal("2840.00"))
        self.assertEqual(_kalshi_effective_threshold("2840"), Decimal("2840"))

    def test_extracts_polymarket_threshold(self) -> None:
        self.assertEqual(
            _polymarket_threshold({"groupItemTitle": "2,840"}),
            Decimal("2840"),
        )
        self.assertEqual(
            _polymarket_threshold({"question": "Ethereum above 2,840 on May 25, 4PM ET?"}),
            Decimal("2840"),
        )


if __name__ == "__main__":
    unittest.main()
