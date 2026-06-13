from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal

from .config import _bool, load_dotenv


@dataclass(frozen=True)
class CrossMarket:
    name: str
    polymarket_yes_asset_id: str
    kalshi_ticker: str
    polymarket_tick_size: str = "0.01"
    kalshi_inverted: bool = False


@dataclass(frozen=True)
class CrossSettings:
    dry_run: bool
    poll_interval_seconds: float
    arbitrage_threshold: Decimal
    order_size: Decimal
    basket_enabled: bool
    basket_min_legs: int
    basket_min_total_edge: Decimal
    basket_max_legs: int
    basket_size_multiplier: Decimal
    basket_cooldown_seconds: float
    max_trades_per_market: int
    min_seconds_between_trades: float
    polymarket_host: str
    polymarket_private_key: str | None
    polymarket_api_key: str | None
    polymarket_api_secret: str | None
    polymarket_api_passphrase: str | None
    polymarket_funder: str | None
    polymarket_signature_type: int
    polymarket_chain_id: int
    polymarket_order_type: str
    kalshi_host: str
    kalshi_key_id: str | None
    kalshi_private_key_path: str | None
    kalshi_private_key_pem: str | None
    kalshi_orders_path: str
    discord_webhook_url: str | None
    markets: list[CrossMarket]
    auto_eth_hourly: bool
    auto_eth_hourly_hours_ahead: int
    auto_eth_hourly_max_markets: int
    auto_eth_hourly_threshold_tolerance: Decimal
    polymarket_gamma_host: str


def load_cross_settings() -> CrossSettings:
    load_dotenv()
    return CrossSettings(
        dry_run=_bool(os.getenv("ARBITRAGE_DRY_RUN"), _bool(os.getenv("POLYMARKET_DRY_RUN"), True)),
        poll_interval_seconds=_float_env("ARBITRAGE_POLL_INTERVAL_SECONDS", "2"),
        arbitrage_threshold=_decimal_env("ARBITRAGE_THRESHOLD", "0.02"),
        order_size=_decimal_env("ARBITRAGE_ORDER_SIZE", "5"),
        basket_enabled=_bool(os.getenv("ARBITRAGE_BASKET_ENABLED"), False),
        basket_min_legs=_int_env("ARBITRAGE_BASKET_MIN_LEGS", "2"),
        basket_min_total_edge=_decimal_env("ARBITRAGE_BASKET_MIN_TOTAL_EDGE", "0.04"),
        basket_max_legs=_int_env("ARBITRAGE_BASKET_MAX_LEGS", "10"),
        basket_size_multiplier=_decimal_env("ARBITRAGE_BASKET_SIZE_MULTIPLIER", "1"),
        basket_cooldown_seconds=_float_env("ARBITRAGE_BASKET_COOLDOWN_SECONDS", "30"),
        max_trades_per_market=_int_env("ARBITRAGE_MAX_TRADES_PER_MARKET", "3"),
        min_seconds_between_trades=_float_env("ARBITRAGE_MIN_SECONDS_BETWEEN_TRADES", "30"),
        polymarket_host=os.getenv("POLYMARKET_CLOB_HOST", "https://clob.polymarket.com"),
        polymarket_private_key=os.getenv("POLYMARKET_PRIVATE_KEY") or None,
        polymarket_api_key=os.getenv("POLYMARKET_API_KEY") or None,
        polymarket_api_secret=os.getenv("POLYMARKET_API_SECRET") or None,
        polymarket_api_passphrase=os.getenv("POLYMARKET_API_PASSPHRASE") or None,
        polymarket_funder=os.getenv("POLYMARKET_FUNDER") or None,
        polymarket_signature_type=int(os.getenv("POLYMARKET_SIGNATURE_TYPE", "0")),
        polymarket_chain_id=int(os.getenv("POLYMARKET_CHAIN_ID", "137")),
        polymarket_order_type=os.getenv("ORDER_TYPE", "FAK").upper(),
        kalshi_host=os.getenv("KALSHI_HOST", "https://api.elections.kalshi.com/trade-api/v2"),
        kalshi_key_id=os.getenv("KALSHI_KEY_ID") or None,
        kalshi_private_key_path=os.getenv("KALSHI_PRIVATE_KEY_PATH") or None,
        kalshi_private_key_pem=os.getenv("KALSHI_PRIVATE_KEY_PEM") or None,
        kalshi_orders_path=os.getenv("KALSHI_ORDERS_PATH", "/portfolio/events/orders"),
        discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL") or None,
        markets=_parse_cross_markets(os.getenv("ARBITRAGE_MARKETS")),
        auto_eth_hourly=_bool(os.getenv("ARBITRAGE_AUTO_ETH_HOURLY"), False),
        auto_eth_hourly_hours_ahead=_int_env("ARBITRAGE_AUTO_ETH_HOURLY_HOURS_AHEAD", "2"),
        auto_eth_hourly_max_markets=_int_env("ARBITRAGE_AUTO_ETH_HOURLY_MAX_MARKETS", "20"),
        auto_eth_hourly_threshold_tolerance=_decimal_env(
            "ARBITRAGE_AUTO_ETH_HOURLY_THRESHOLD_TOLERANCE", "0.01"
        ),
        polymarket_gamma_host=os.getenv("POLYMARKET_GAMMA_HOST", "https://gamma-api.polymarket.com"),
    )


def _parse_cross_markets(raw: str | None) -> list[CrossMarket]:
    if not raw:
        return []
    markets: list[CrossMarket] = []
    for item in raw.split(","):
        parts = [part.strip() for part in item.split(":")]
        if len(parts) < 3:
            raise ValueError(
                "Each ARBITRAGE_MARKETS item must be name:polymarket_yes_asset_id:kalshi_ticker"
                "[:polymarket_tick_size[:kalshi_inverted]]"
            )
        markets.append(
            CrossMarket(
                name=parts[0],
                polymarket_yes_asset_id=parts[1],
                kalshi_ticker=parts[2],
                polymarket_tick_size=parts[3] if len(parts) >= 4 and parts[3] else "0.01",
                kalshi_inverted=_bool(parts[4], False) if len(parts) >= 5 else False,
            )
        )
    return markets


def _clean_env_value(name: str, default: str) -> str:
    value = os.getenv(name, default)
    return value.split("#", 1)[0].strip()


def _decimal_env(name: str, default: str) -> Decimal:
    return Decimal(_clean_env_value(name, default))


def _int_env(name: str, default: str) -> int:
    return int(_clean_env_value(name, default))


def _float_env(name: str, default: str) -> float:
    return float(_clean_env_value(name, default))
