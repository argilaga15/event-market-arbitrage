from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal


@dataclass
class TopOfBook:
    bid: Decimal | None = None
    ask: Decimal | None = None


@dataclass
class AssetBook:
    bids: dict[Decimal, Decimal] = field(default_factory=dict)
    asks: dict[Decimal, Decimal] = field(default_factory=dict)
    top: TopOfBook = field(default_factory=TopOfBook)

    def replace(self, bids: list[dict[str, str]], asks: list[dict[str, str]]) -> None:
        self.bids = _levels(bids)
        self.asks = _levels(asks)
        self._refresh_top()

    def apply_level(self, side: str, price: str, size: str) -> None:
        book_side = self.bids if side.upper() == "BUY" else self.asks
        px = Decimal(price)
        sz = Decimal(size)
        if sz == 0:
            book_side.pop(px, None)
        else:
            book_side[px] = sz
        self._refresh_top()

    def apply_best(self, bid: str | None, ask: str | None) -> None:
        if bid not in {None, ""}:
            self.top.bid = Decimal(bid)
        if ask not in {None, ""}:
            self.top.ask = Decimal(ask)

    def _refresh_top(self) -> None:
        self.top.bid = max(self.bids) if self.bids else self.top.bid
        self.top.ask = min(self.asks) if self.asks else self.top.ask


class OrderBookStore:
    def __init__(self) -> None:
        self._books: dict[str, AssetBook] = {}

    def get(self, asset_id: str) -> AssetBook:
        return self._books.setdefault(asset_id, AssetBook())

    def top(self, asset_id: str) -> TopOfBook:
        return self.get(asset_id).top

    def handle_event(self, event: dict) -> None:
        event_type = event.get("event_type")
        if event_type == "book":
            self.get(event["asset_id"]).replace(event.get("bids", []), event.get("asks", []))
            return
        if event_type == "price_change":
            for change in event.get("price_changes", []):
                asset_book = self.get(change["asset_id"])
                asset_book.apply_level(change["side"], change["price"], change["size"])
                asset_book.apply_best(change.get("best_bid"), change.get("best_ask"))
            return
        if event_type == "best_bid_ask":
            self.get(event["asset_id"]).apply_best(event.get("best_bid"), event.get("best_ask"))


def _levels(levels: list[dict[str, str]]) -> dict[Decimal, Decimal]:
    return {
        Decimal(level["price"]): Decimal(level["size"])
        for level in levels
        if Decimal(level.get("size", "0")) > 0
    }
