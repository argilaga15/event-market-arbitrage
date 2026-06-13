from __future__ import annotations

import asyncio

from .alerts import DiscordAlert
from .basket_strategy import BasketArbitrageStrategy
from .cross_config import load_cross_settings
from .cross_discovery import resolve_cross_markets
from .cross_execution import CrossVenueExecutor
from .cross_strategy import CrossVenueArbitrageStrategy
from .kalshi import KalshiClient
from .polymarket_rest import PolymarketBookUnavailable, PolymarketRestMarketData


async def main() -> None:
    settings = load_cross_settings()
    markets = await resolve_cross_markets(settings)
    if markets != settings.markets:
        settings = settings.__class__(**{**settings.__dict__, "markets": markets})
    if not settings.markets:
        raise RuntimeError(
            "No cross-venue markets configured or discovered. Set ARBITRAGE_MARKETS manually, "
            "or set ARBITRAGE_AUTO_ETH_HOURLY=true and make sure exact ETH hourly threshold "
            "markets are open on both venues."
        )

    polymarket = PolymarketRestMarketData(settings.polymarket_host)
    kalshi = KalshiClient(
        host=settings.kalshi_host,
        key_id=settings.kalshi_key_id,
        private_key_path=settings.kalshi_private_key_path,
        private_key_pem=settings.kalshi_private_key_pem,
        orders_path=settings.kalshi_orders_path,
    )
    strategy = CrossVenueArbitrageStrategy(settings)
    basket_strategy = BasketArbitrageStrategy(settings)
    executor = CrossVenueExecutor(settings, kalshi)
    alerts = DiscordAlert(settings.discord_webhook_url)

    print(
        f"Starting Polymarket/Kalshi arb: markets={len(settings.markets)} dry_run={settings.dry_run}",
        flush=True,
    )
    disabled_markets: set[str] = set()
    while True:
        cycle_signals = []
        for market in settings.markets:
            if market.name in disabled_markets:
                continue
            try:
                pm_quote, kalshi_quote = await asyncio.gather(
                    polymarket.yes_quote(market.polymarket_yes_asset_id),
                    kalshi.yes_quote(market.kalshi_ticker, market.kalshi_inverted),
                )
                signal = strategy.evaluate(market, pm_quote, kalshi_quote)
                if signal is None:
                    continue
                if settings.basket_enabled:
                    cycle_signals.append(signal)
                    continue
                results = await executor.execute(signal)
                strategy.mark_traded(signal)
                await alerts.send_text(
                    "Cross-venue arb\n"
                    f"Market: {signal.market_name}\n"
                    f"Signal: {signal.kind} edge={signal.edge}\n"
                    f"Buy {signal.buy_venue} @ {signal.buy_price}; "
                    f"sell {signal.sell_venue} @ {signal.sell_price}\n"
                    f"Orders: {results}"
                )
            except PolymarketBookUnavailable as exc:
                disabled_markets.add(market.name)
                print(f"{market.name}: {exc}; disabled until restart/discovery refresh.", flush=True)
            except Exception as exc:
                print(f"{market.name}: {exc}", flush=True)
        basket = basket_strategy.evaluate(cycle_signals)
        if basket is not None:
            results = await executor.execute_basket(basket)
            basket_strategy.mark_traded()
            for signal in basket.signals:
                strategy.mark_traded(signal)
            await alerts.send_text(
                "Cross-venue basket arb\n"
                f"Signal: {basket.kind} legs={len(basket.signals)} total_edge={basket.total_edge}\n"
                f"Markets: {', '.join(signal.market_name for signal in basket.signals)}\n"
                f"Orders: {results}"
            )
        await asyncio.sleep(settings.poll_interval_seconds)


if __name__ == "__main__":
    asyncio.run(main())
