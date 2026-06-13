from __future__ import annotations

import httpx

from .strategy import Signal


class DiscordAlert:
    def __init__(self, webhook_url: str | None) -> None:
        self.webhook_url = webhook_url

    async def send(self, signal: Signal, order_results: list[dict]) -> None:
        message = (
            f"Polymarket dislocation: {signal.market.name}\n"
            f"Signal: {signal.kind} edge={signal.edge}\n"
            f"YES={signal.yes_price} NO={signal.no_price}\n"
            f"Orders: {order_results}"
        )
        await self.send_text(message)

    async def send_text(self, message: str) -> None:
        print(message, flush=True)
        if not self.webhook_url:
            return
        async with httpx.AsyncClient(timeout=10) as client:
            await client.post(self.webhook_url, json={"content": message[:1900]})
