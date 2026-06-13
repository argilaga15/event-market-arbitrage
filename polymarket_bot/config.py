from __future__ import annotations

import os
from dataclasses import dataclass
from decimal import Decimal

try:
    from dotenv import load_dotenv
except ModuleNotFoundError:
    def load_dotenv() -> bool:
        return False


def _bool(value: str | None, default: bool = False) -> bool:
    if value is None or value == "":
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


def _decimal(name: str, default: str) -> Decimal:
    return Decimal(os.getenv(name, default))


@dataclass(frozen=True)
class MarketPair:
    name: str
    yes_asset_id: str
    no_asset_id: str
    tick_size: str = "0.01"
    neg_risk: bool = False

    @property
    def asset_ids(self) -> tuple[str, str]:
        return self.yes_asset_id, self.no_asset_id


@dataclass(frozen=True)
class Settings:
    dry_run: bool
    clob_host: str
    ws_url: str
    chain_id: int
    private_key: str | None
    api_key: str | None
    api_secret: str | None
    api_passphrase: str | None
    funder: str | None
    signature_type: int
    discord_webhook_url: str | None
    markets: list[MarketPair]
    gamma_host: str
    auto_discover_markets: bool
    auto_discover_limit: int
    auto_discover_query: str | None
    auto_discover_slug_contains: str | None
    auto_discover_category: str | None
    auto_discover_min_liquidity: Decimal
    auto_discover_min_volume: Decimal
    auto_discover_max_spread: Decimal | None
    auto_discover_include_neg_risk: bool
    dislocation_threshold: Decimal
    order_size_shares: Decimal
    max_order_price_slippage: Decimal
    min_seconds_between_trades: float
    max_trades_per_market: int
    order_type: str

    @property
    def asset_ids(self) -> list[str]:
        return [asset_id for market in self.markets for asset_id in market.asset_ids]


def _parse_markets(raw: str | None) -> list[MarketPair]:
    markets: list[MarketPair] = []
    if not raw:
        return markets

    for item in raw.split(","):
        parts = [part.strip() for part in item.split(":")]
        if len(parts) < 3:
            raise ValueError(
                "Each POLYMARKET_MARKETS item must be name:yes_asset_id:no_asset_id[:tick_size[:neg_risk]]"
            )
        markets.append(
            MarketPair(
                name=parts[0],
                yes_asset_id=parts[1],
                no_asset_id=parts[2],
                tick_size=parts[3] if len(parts) >= 4 and parts[3] else "0.01",
                neg_risk=_bool(parts[4], False) if len(parts) >= 5 else False,
            )
        )
    return markets


def load_settings() -> Settings:
    load_dotenv()
    return Settings(
        dry_run=_bool(os.getenv("POLYMARKET_DRY_RUN"), True),
        clob_host=os.getenv("POLYMARKET_CLOB_HOST", "https://clob.polymarket.com"),
        ws_url=os.getenv("POLYMARKET_WS_URL", "wss://ws-subscriptions-clob.polymarket.com/ws/market"),
        chain_id=int(os.getenv("POLYMARKET_CHAIN_ID", "137")),
        private_key=os.getenv("POLYMARKET_PRIVATE_KEY") or None,
        api_key=os.getenv("POLYMARKET_API_KEY") or None,
        api_secret=os.getenv("POLYMARKET_API_SECRET") or None,
        api_passphrase=os.getenv("POLYMARKET_API_PASSPHRASE") or None,
        funder=os.getenv("POLYMARKET_FUNDER") or None,
        signature_type=int(os.getenv("POLYMARKET_SIGNATURE_TYPE", "0")),
        discord_webhook_url=os.getenv("DISCORD_WEBHOOK_URL") or None,
        markets=_parse_markets(os.getenv("POLYMARKET_MARKETS")),
        gamma_host=os.getenv("POLYMARKET_GAMMA_HOST", "https://gamma-api.polymarket.com"),
        auto_discover_markets=_bool(os.getenv("POLYMARKET_AUTO_DISCOVER_MARKETS"), True),
        auto_discover_limit=int(os.getenv("POLYMARKET_AUTO_DISCOVER_LIMIT", "50")),
        auto_discover_query=os.getenv("POLYMARKET_AUTO_DISCOVER_QUERY") or None,
        auto_discover_slug_contains=os.getenv("POLYMARKET_AUTO_DISCOVER_SLUG_CONTAINS") or None,
        auto_discover_category=os.getenv("POLYMARKET_AUTO_DISCOVER_CATEGORY") or None,
        auto_discover_min_liquidity=_decimal("POLYMARKET_AUTO_DISCOVER_MIN_LIQUIDITY", "0"),
        auto_discover_min_volume=_decimal("POLYMARKET_AUTO_DISCOVER_MIN_VOLUME", "0"),
        auto_discover_max_spread=(
            _decimal("POLYMARKET_AUTO_DISCOVER_MAX_SPREAD", "1")
            if os.getenv("POLYMARKET_AUTO_DISCOVER_MAX_SPREAD")
            else None
        ),
        auto_discover_include_neg_risk=_bool(os.getenv("POLYMARKET_AUTO_DISCOVER_INCLUDE_NEG_RISK"), True),
        dislocation_threshold=_decimal("DISLOCATION_THRESHOLD", "0.015"),
        order_size_shares=_decimal("ORDER_SIZE_SHARES", "5"),
        max_order_price_slippage=_decimal("MAX_ORDER_PRICE_SLIPPAGE", "0.003"),
        min_seconds_between_trades=float(os.getenv("MIN_SECONDS_BETWEEN_TRADES", "30")),
        max_trades_per_market=int(os.getenv("MAX_TRADES_PER_MARKET", "3")),
        order_type=os.getenv("ORDER_TYPE", "FAK").upper(),
    )
