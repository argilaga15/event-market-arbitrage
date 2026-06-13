from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal


@dataclass(frozen=True)
class VenueQuote:
    venue: str
    contract_id: str
    bid: Decimal | None
    ask: Decimal | None


@dataclass(frozen=True)
class CrossOrderIntent:
    venue: str
    contract_id: str
    side: str
    outcome: str
    price: Decimal
    size: Decimal
    tick_size: str = "0.01"


@dataclass(frozen=True)
class CrossSignal:
    market_name: str
    kind: str
    edge: Decimal
    buy_venue: str
    sell_venue: str
    buy_price: Decimal
    sell_price: Decimal
    intents: tuple[CrossOrderIntent, CrossOrderIntent]


@dataclass(frozen=True)
class BasketSignal:
    name: str
    kind: str
    total_edge: Decimal
    signals: tuple[CrossSignal, ...]
    intents: tuple[CrossOrderIntent, ...]
