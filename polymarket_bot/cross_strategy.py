from __future__ import annotations

import time
from decimal import Decimal

from .cross_config import CrossMarket, CrossSettings
from .cross_models import CrossOrderIntent, CrossSignal, VenueQuote


class CrossVenueArbitrageStrategy:
    def __init__(self, settings: CrossSettings) -> None:
        self.settings = settings
        self._last_trade_at: dict[str, float] = {}
        self._trade_count: dict[str, int] = {}

    def evaluate(
        self,
        market: CrossMarket,
        polymarket: VenueQuote,
        kalshi: VenueQuote,
    ) -> CrossSignal | None:
        if self._trade_count.get(market.name, 0) >= self.settings.max_trades_per_market:
            return None
        if time.monotonic() - self._last_trade_at.get(market.name, 0) < self.settings.min_seconds_between_trades:
            return None

        pm_to_k = self._buy_sell_signal(market, polymarket, kalshi)
        k_to_pm = self._buy_sell_signal(market, kalshi, polymarket)
        candidates = [signal for signal in (pm_to_k, k_to_pm) if signal is not None]
        if not candidates:
            return None
        return max(candidates, key=lambda signal: signal.edge)

    def mark_traded(self, signal: CrossSignal) -> None:
        self._last_trade_at[signal.market_name] = time.monotonic()
        self._trade_count[signal.market_name] = self._trade_count.get(signal.market_name, 0) + 1

    def _buy_sell_signal(
        self,
        market: CrossMarket,
        buy_quote: VenueQuote,
        sell_quote: VenueQuote,
    ) -> CrossSignal | None:
        if buy_quote.ask is None or sell_quote.bid is None:
            return None
        edge = sell_quote.bid - buy_quote.ask
        if edge < self.settings.arbitrage_threshold:
            return None
        return CrossSignal(
            market_name=market.name,
            kind=f"BUY_{buy_quote.venue.upper()}_SELL_{sell_quote.venue.upper()}",
            edge=edge,
            buy_venue=buy_quote.venue,
            sell_venue=sell_quote.venue,
            buy_price=buy_quote.ask,
            sell_price=sell_quote.bid,
            intents=(
                _intent(market, buy_quote, "BUY", buy_quote.ask, self.settings.order_size),
                _intent(market, sell_quote, "SELL", sell_quote.bid, self.settings.order_size),
            ),
        )


def _intent(
    market: CrossMarket,
    quote: VenueQuote,
    side: str,
    price: Decimal,
    size: Decimal,
) -> CrossOrderIntent:
    outcome = "yes"
    if quote.venue == "kalshi" and market.kalshi_inverted:
        outcome = "no"
    tick_size = market.polymarket_tick_size if quote.venue == "polymarket" else "0.01"
    return CrossOrderIntent(
        venue=quote.venue,
        contract_id=quote.contract_id,
        side=side,
        outcome=outcome,
        price=price,
        size=size,
        tick_size=tick_size,
    )
