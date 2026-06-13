from __future__ import annotations

import asyncio

from .alerts import DiscordAlert
from .config import load_settings
from .discovery import resolve_markets
from .execution import OrderExecutor
from .listener import PolymarketListener
from .orderbook import OrderBookStore
from .strategy import ThresholdStrategy


async def main() -> None:
    settings = load_settings()
    markets = await resolve_markets(settings)
    if markets != settings.markets:
        settings = settings.__class__(**{**settings.__dict__, "markets": markets})
    print(
        f"Starting Polymarket bot: markets={len(settings.markets)} dry_run={settings.dry_run}",
        flush=True,
    )
    for market in settings.markets[:10]:
        print(f"Watching {market.name}: YES={market.yes_asset_id} NO={market.no_asset_id}", flush=True)
    if len(settings.markets) > 10:
        print(f"...and {len(settings.markets) - 10} more markets", flush=True)
    listener = PolymarketListener(
        settings=settings,
        books=OrderBookStore(),
        strategy=ThresholdStrategy(settings),
        executor=OrderExecutor(settings),
        alerts=DiscordAlert(settings.discord_webhook_url),
    )
    await listener.run_forever()


if __name__ == "__main__":
    asyncio.run(main())
