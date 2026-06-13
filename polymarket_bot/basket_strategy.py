from __future__ import annotations

import time
from dataclasses import replace
from decimal import Decimal

from .cross_config import CrossSettings
from .cross_models import BasketSignal, CrossOrderIntent, CrossSignal


class BasketArbitrageStrategy:
    def __init__(self, settings: CrossSettings) -> None:
        self.settings = settings
        self._last_basket_at = 0.0

    def evaluate(self, signals: list[CrossSignal]) -> BasketSignal | None:
        if not self.settings.basket_enabled:
            return None
        if time.monotonic() - self._last_basket_at < self.settings.basket_cooldown_seconds:
            return None

        ranked = sorted(signals, key=lambda signal: signal.edge, reverse=True)
        selected = ranked[: self.settings.basket_max_legs]
        if len(selected) < self.settings.basket_min_legs:
            return None

        total_edge = sum((signal.edge for signal in selected), Decimal("0"))
        if total_edge < self.settings.basket_min_total_edge:
            return None

        intents = tuple(
            _scale_intent(intent, self.settings.basket_size_multiplier)
            for signal in selected
            for intent in signal.intents
        )
        return BasketSignal(
            name="cross-venue-basket",
            kind="BASKET_STAT_ARB",
            total_edge=total_edge,
            signals=tuple(selected),
            intents=intents,
        )

    def mark_traded(self) -> None:
        self._last_basket_at = time.monotonic()


def _scale_intent(intent: CrossOrderIntent, multiplier: Decimal) -> CrossOrderIntent:
    return replace(intent, size=intent.size * multiplier)
