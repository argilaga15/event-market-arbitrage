from __future__ import annotations

import asyncio
from dataclasses import asdict

from .cross_config import CrossSettings
from .cross_models import BasketSignal, CrossOrderIntent, CrossSignal
from .kalshi import KalshiClient


class CrossVenueExecutor:
    def __init__(self, settings: CrossSettings, kalshi: KalshiClient) -> None:
        self.settings = settings
        self.kalshi = kalshi
        self._polymarket_client = None
        self._polymarket_types = None

    async def execute(self, signal: CrossSignal) -> list[dict]:
        if self.settings.dry_run:
            return [{"dry_run": True, **asdict(intent)} for intent in signal.intents]
        return await asyncio.gather(*(self._execute_intent(intent) for intent in signal.intents))

    async def execute_basket(self, basket: BasketSignal) -> list[dict]:
        if self.settings.dry_run:
            return [{"dry_run": True, **asdict(intent)} for intent in basket.intents]
        return await asyncio.gather(*(self._execute_intent(intent) for intent in basket.intents))

    async def _execute_intent(self, intent: CrossOrderIntent) -> dict:
        if intent.venue == "kalshi":
            response = await self.kalshi.place_order(intent)
            return {"venue": "kalshi", "response": response}
        if intent.venue == "polymarket":
            response = await asyncio.to_thread(self._place_polymarket_order, intent)
            return {"venue": "polymarket", "response": response}
        raise ValueError(f"Unsupported venue: {intent.venue}")

    def _place_polymarket_order(self, intent: CrossOrderIntent) -> dict:
        client, types = self._get_polymarket_client()
        order_args = types["OrderArgs"](
            token_id=intent.contract_id,
            price=float(intent.price),
            side=types["Side"][intent.side],
            size=float(intent.size),
        )
        options = types["PartialCreateOrderOptions"](tick_size=intent.tick_size)
        return client.create_and_post_order(
            order_args=order_args,
            options=options,
            order_type=types["OrderType"][self.settings.polymarket_order_type],
        )

    def _get_polymarket_client(self):
        if self._polymarket_client is not None:
            return self._polymarket_client, self._polymarket_types
        if not self.settings.polymarket_private_key:
            raise RuntimeError("POLYMARKET_PRIVATE_KEY is required for live Polymarket trading")
        if not all(
            [
                self.settings.polymarket_api_key,
                self.settings.polymarket_api_secret,
                self.settings.polymarket_api_passphrase,
            ]
        ):
            raise RuntimeError("Polymarket API key, secret, and passphrase are required")

        from py_clob_client_v2 import (
            ApiCreds,
            ClobClient,
            OrderArgs,
            OrderType,
            PartialCreateOrderOptions,
            Side,
        )

        creds = ApiCreds(
            api_key=self.settings.polymarket_api_key,
            api_secret=self.settings.polymarket_api_secret,
            api_passphrase=self.settings.polymarket_api_passphrase,
        )
        kwargs = {
            "host": self.settings.polymarket_host,
            "chain_id": self.settings.polymarket_chain_id,
            "key": self.settings.polymarket_private_key,
            "creds": creds,
        }
        if self.settings.polymarket_funder:
            kwargs["funder"] = self.settings.polymarket_funder
        if self.settings.polymarket_signature_type is not None:
            kwargs["signature_type"] = self.settings.polymarket_signature_type
        try:
            self._polymarket_client = ClobClient(**kwargs)
        except TypeError:
            kwargs.pop("signature_type", None)
            self._polymarket_client = ClobClient(**kwargs)
        self._polymarket_types = {
            "OrderArgs": OrderArgs,
            "OrderType": OrderType,
            "PartialCreateOrderOptions": PartialCreateOrderOptions,
            "Side": Side,
        }
        return self._polymarket_client, self._polymarket_types
