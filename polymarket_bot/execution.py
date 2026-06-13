from __future__ import annotations

import asyncio
from dataclasses import asdict

from .config import Settings
from .strategy import OrderIntent, Signal


class OrderExecutor:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self._client = None
        self._types = None

    async def execute(self, signal: Signal) -> list[dict]:
        if self.settings.dry_run:
            return [{"dry_run": True, **asdict(intent)} for intent in signal.intents]
        return await asyncio.to_thread(self._execute_sync, signal)

    def _execute_sync(self, signal: Signal) -> list[dict]:
        client, types = self._get_client()
        results: list[dict] = []
        for intent in signal.intents:
            order_args = types["OrderArgs"](
                token_id=intent.asset_id,
                price=float(intent.price),
                side=types["Side"][intent.side],
                size=float(intent.size),
            )
            try:
                options = types["PartialCreateOrderOptions"](
                    tick_size=intent.tick_size,
                    neg_risk=intent.neg_risk,
                )
            except TypeError:
                options = types["PartialCreateOrderOptions"](tick_size=intent.tick_size)
            response = client.create_and_post_order(
                order_args=order_args,
                options=options,
                order_type=types["OrderType"][self.settings.order_type],
            )
            results.append({"asset_id": intent.asset_id, "side": intent.side, "response": response})
        return results

    def _get_client(self):
        if self._client is not None:
            return self._client, self._types
        if not self.settings.private_key:
            raise RuntimeError("POLYMARKET_PRIVATE_KEY is required when POLYMARKET_DRY_RUN=false")
        if not all([self.settings.api_key, self.settings.api_secret, self.settings.api_passphrase]):
            raise RuntimeError("CLOB API key, secret, and passphrase are required for live trading")

        from py_clob_client_v2 import (
            ApiCreds,
            ClobClient,
            OrderArgs,
            OrderType,
            PartialCreateOrderOptions,
            Side,
        )

        creds = ApiCreds(
            api_key=self.settings.api_key,
            api_secret=self.settings.api_secret,
            api_passphrase=self.settings.api_passphrase,
        )
        kwargs = {
            "host": self.settings.clob_host,
            "chain_id": self.settings.chain_id,
            "key": self.settings.private_key,
            "creds": creds,
        }
        if self.settings.funder:
            kwargs["funder"] = self.settings.funder
        if self.settings.signature_type is not None:
            kwargs["signature_type"] = self.settings.signature_type
        try:
            self._client = ClobClient(**kwargs)
        except TypeError:
            kwargs.pop("signature_type", None)
            self._client = ClobClient(**kwargs)
        self._types = {
            "OrderArgs": OrderArgs,
            "OrderType": OrderType,
            "PartialCreateOrderOptions": PartialCreateOrderOptions,
            "Side": Side,
        }
        return self._client, self._types
