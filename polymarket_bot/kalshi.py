from __future__ import annotations

import base64
import time
import uuid
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse

import httpx

from .cross_models import CrossOrderIntent, VenueQuote


class KalshiClient:
    def __init__(
        self,
        host: str,
        key_id: str | None = None,
        private_key_path: str | None = None,
        private_key_pem: str | None = None,
        orders_path: str = "/portfolio/events/orders",
    ) -> None:
        self.host = host.rstrip("/")
        self.key_id = key_id
        self.private_key_path = private_key_path
        self.private_key_pem = private_key_pem
        self.orders_path = orders_path
        self._private_key = None

    async def yes_quote(self, ticker: str, inverted: bool = False) -> VenueQuote:
        async with httpx.AsyncClient(base_url=self.host, timeout=10) as client:
            response = await client.get(f"/markets/{ticker}/orderbook")
            response.raise_for_status()
            payload = response.json()

        orderbook = payload.get("orderbook", payload)
        yes_bid = _best_kalshi_bid(orderbook.get("yes_dollars") or orderbook.get("yes") or [])
        no_bid = _best_kalshi_bid(orderbook.get("no_dollars") or orderbook.get("no") or [])
        quote = _quote_from_yes_no(ticker, yes_bid, no_bid)
        if not inverted:
            return quote
        return VenueQuote(
            venue="kalshi",
            contract_id=ticker,
            bid=no_bid,
            ask=(Decimal("1") - yes_bid) if yes_bid is not None else None,
        )

    async def place_order(self, intent: CrossOrderIntent) -> dict:
        headers = self._headers("POST", self.orders_path)
        body = _kalshi_order_body(intent)
        async with httpx.AsyncClient(base_url=self.host, timeout=10) as client:
            response = await client.post(self.orders_path, headers=headers, json=body)
            response.raise_for_status()
            return response.json()

    def _headers(self, method: str, path: str) -> dict[str, str]:
        if not self.key_id:
            raise RuntimeError("KALSHI_KEY_ID is required for live Kalshi trading")
        timestamp_ms = str(int(time.time() * 1000))
        parsed = urlparse(self.host + path)
        message = f"{timestamp_ms}{method.upper()}{parsed.path}".encode("utf-8")
        signature = self._sign(message)
        return {
            "KALSHI-ACCESS-KEY": self.key_id,
            "KALSHI-ACCESS-SIGNATURE": signature,
            "KALSHI-ACCESS-TIMESTAMP": timestamp_ms,
        }

    def _sign(self, message: bytes) -> str:
        from cryptography.hazmat.primitives import hashes, serialization
        from cryptography.hazmat.primitives.asymmetric import padding

        if self._private_key is None:
            if self.private_key_pem:
                key_bytes = self.private_key_pem.encode("utf-8")
            elif self.private_key_path:
                key_bytes = Path(self.private_key_path).read_bytes()
            else:
                raise RuntimeError("KALSHI_PRIVATE_KEY_PATH or KALSHI_PRIVATE_KEY_PEM is required")
            self._private_key = serialization.load_pem_private_key(key_bytes, password=None)
        signature = self._private_key.sign(
            message,
            padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
            hashes.SHA256(),
        )
        return base64.b64encode(signature).decode("utf-8")


def _quote_from_yes_no(ticker: str, yes_bid: Decimal | None, no_bid: Decimal | None) -> VenueQuote:
    ask = (Decimal("1") - no_bid) if no_bid is not None else None
    return VenueQuote("kalshi", ticker, yes_bid, ask)


def _best_kalshi_bid(levels: list) -> Decimal | None:
    prices: list[Decimal] = []
    for level in levels:
        if isinstance(level, dict):
            raw_price = level.get("price") or level.get("p")
        elif isinstance(level, (list, tuple)) and level:
            raw_price = level[0]
        else:
            raw_price = None
        if raw_price in {None, ""}:
            continue
        price = Decimal(str(raw_price))
        if price > 1:
            price = price / Decimal("100")
        prices.append(price)
    return max(prices) if prices else None


def _kalshi_order_body(intent: CrossOrderIntent) -> dict:
    price_cents = int((intent.price * Decimal("100")).to_integral_value())
    body = {
        "ticker": intent.contract_id,
        "client_order_id": str(uuid.uuid4()),
        "type": "limit",
        "action": "buy" if intent.side == "BUY" else "sell",
        "side": intent.outcome.lower(),
        "count": int(intent.size),
        "time_in_force": "immediate_or_cancel",
        "self_trade_prevention_type": "taker_at_cross",
    }
    body[f"{intent.outcome.lower()}_price"] = price_cents
    return body
