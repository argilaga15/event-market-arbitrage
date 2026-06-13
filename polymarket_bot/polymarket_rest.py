from __future__ import annotations

from decimal import Decimal

import httpx

from .cross_models import VenueQuote


class PolymarketBookUnavailable(RuntimeError):
    def __init__(self, asset_id: str) -> None:
        super().__init__(f"Polymarket book unavailable for token_id={asset_id}")
        self.asset_id = asset_id


class PolymarketRestMarketData:
    def __init__(self, host: str) -> None:
        self.host = host.rstrip("/")

    async def yes_quote(self, asset_id: str) -> VenueQuote:
        async with httpx.AsyncClient(base_url=self.host, timeout=10) as client:
            response = await client.get("/book", params={"token_id": asset_id})
            if response.status_code == 404:
                raise PolymarketBookUnavailable(asset_id)
            response.raise_for_status()
            payload = response.json()
        bid = _best(payload.get("bids", []), "bid")
        ask = _best(payload.get("asks", []), "ask")
        return VenueQuote("polymarket", asset_id, bid, ask)


def _best(levels: list, side: str) -> Decimal | None:
    prices = [_price(level) for level in levels]
    prices = [price for price in prices if price is not None]
    if not prices:
        return None
    return max(prices) if side == "bid" else min(prices)


def _price(level) -> Decimal | None:
    if isinstance(level, dict):
        value = level.get("price")
    elif isinstance(level, (list, tuple)) and level:
        value = level[0]
    else:
        value = None
    if value in {None, ""}:
        return None
    return Decimal(str(value))
