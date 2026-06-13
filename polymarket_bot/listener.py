from __future__ import annotations

import asyncio
import json

import websockets

from .alerts import DiscordAlert
from .config import Settings
from .execution import OrderExecutor
from .orderbook import OrderBookStore
from .strategy import ThresholdStrategy


class PolymarketListener:
    def __init__(
        self,
        settings: Settings,
        books: OrderBookStore,
        strategy: ThresholdStrategy,
        executor: OrderExecutor,
        alerts: DiscordAlert,
    ) -> None:
        self.settings = settings
        self.books = books
        self.strategy = strategy
        self.executor = executor
        self.alerts = alerts

    async def run_forever(self) -> None:
        if not self.settings.markets:
            raise RuntimeError(
                "No markets discovered. Loosen POLYMARKET_AUTO_DISCOVER_* filters or set POLYMARKET_MARKETS manually."
            )

        backoff = 1
        while True:
            try:
                await self._connect_once()
                backoff = 1
            except Exception as exc:
                print(f"WebSocket disconnected: {exc}. Reconnecting in {backoff}s", flush=True)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    async def _connect_once(self) -> None:
        async with websockets.connect(self.settings.ws_url, ping_interval=None) as ws:
            await ws.send(
                json.dumps(
                    {
                        "assets_ids": self.settings.asset_ids,
                        "type": "market",
                        "custom_feature_enabled": True,
                    }
                )
            )
            heartbeat = asyncio.create_task(self._heartbeat(ws))
            try:
                async for raw in ws:
                    if raw == "PONG":
                        continue
                    await self._handle_raw(raw)
            finally:
                heartbeat.cancel()

    async def _heartbeat(self, ws) -> None:
        while True:
            await asyncio.sleep(10)
            await ws.send("PING")

    async def _handle_raw(self, raw: str) -> None:
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            print(f"Non-JSON WebSocket message: {raw}", flush=True)
            return

        events = payload if isinstance(payload, list) else [payload]
        for event in events:
            if not isinstance(event, dict):
                continue
            self.books.handle_event(event)
            for market in self.settings.markets:
                signal = self.strategy.evaluate(self.books, market)
                if signal is None:
                    continue
                results = await self.executor.execute(signal)
                self.strategy.mark_traded(signal)
                await self.alerts.send(signal, results)
