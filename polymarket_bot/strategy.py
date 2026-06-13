from __future__ import annotations

import time
from dataclasses import dataclass
from decimal import Decimal

from .config import MarketPair, Settings
from .orderbook import OrderBookStore


@dataclass(frozen=True)
class OrderIntent:
    asset_id: str
    side: str
    price: Decimal
    size: Decimal
    tick_size: str
    neg_risk: bool


@dataclass(frozen=True)
class Signal:
    market: MarketPair
    kind: str
    edge: Decimal
    yes_price: Decimal
    no_price: Decimal
    intents: tuple[OrderIntent, OrderIntent]


class ThresholdStrategy:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._last_trade_at: dict[str, float] = {}
        self._trade_count: dict[str, int] = {}

    def evaluate(self, books: OrderBookStore, market: MarketPair) -> Signal | None:
        if self._trade_count.get(market.name, 0) >= self.settings.max_trades_per_market:
            return None
        if time.monotonic() - self._last_trade_at.get(market.name, 0) < self.settings.min_seconds_between_trades:
            return None

        yes = books.top(market.yes_asset_id)
        no = books.top(market.no_asset_id)

        if yes.ask is not None and no.ask is not None:
            ask_sum = yes.ask + no.ask
            edge = Decimal("1") - ask_sum
            if edge >= self.settings.dislocation_threshold:
                return Signal(
                    market=market,
                    kind="BUY_BOTH",
                    edge=edge,
                    yes_price=yes.ask,
                    no_price=no.ask,
                    intents=(
                        self._intent(market, market.yes_asset_id, "BUY", yes.ask),
                        self._intent(market, market.no_asset_id, "BUY", no.ask),
                    ),
                )

        if yes.bid is not None and no.bid is not None:
            bid_sum = yes.bid + no.bid
            edge = bid_sum - Decimal("1")
            if edge >= self.settings.dislocation_threshold:
                return Signal(
                    market=market,
                    kind="SELL_BOTH",
                    edge=edge,
                    yes_price=yes.bid,
                    no_price=no.bid,
                    intents=(
                        self._intent(market, market.yes_asset_id, "SELL", yes.bid),
                        self._intent(market, market.no_asset_id, "SELL", no.bid),
                    ),
                )
        return None

    def mark_traded(self, signal: Signal) -> None:
        self._last_trade_at[signal.market.name] = time.monotonic()
        self._trade_count[signal.market.name] = self._trade_count.get(signal.market.name, 0) + 1

    def _intent(self, market: MarketPair, asset_id: str, side: str, top_price: Decimal) -> OrderIntent:
        slip = self.settings.max_order_price_slippage
        if side == "BUY":
            price = min(Decimal("0.999"), top_price + slip)
        else:
            price = max(Decimal("0.001"), top_price - slip)
        return OrderIntent(
            asset_id=asset_id,
            side=side,
            price=price,
            size=self.settings.order_size_shares,
            tick_size=market.tick_size,
            neg_risk=market.neg_risk,
        )
