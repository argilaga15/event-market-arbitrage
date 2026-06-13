from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

import httpx

from .cross_config import CrossMarket, CrossSettings


ET = ZoneInfo("America/New_York")


@dataclass(frozen=True)
class KalshiEthContract:
    ticker: str
    close_time: datetime
    threshold: Decimal


@dataclass(frozen=True)
class PolymarketEthContract:
    yes_asset_id: str
    close_time: datetime
    threshold: Decimal
    tick_size: str


async def resolve_cross_markets(settings: CrossSettings) -> list[CrossMarket]:
    if settings.markets:
        return settings.markets
    if settings.auto_eth_hourly:
        return await discover_eth_hourly_markets(settings)
    return []


async def discover_eth_hourly_markets(settings: CrossSettings) -> list[CrossMarket]:
    kalshi_contracts = await _fetch_kalshi_eth_contracts(settings)
    if not kalshi_contracts:
        print("ETH hourly discovery: no open Kalshi KXETHD contracts found.", flush=True)
        return []

    polymarket_by_key: dict[tuple[str, Decimal], PolymarketEthContract] = {}
    for close_time in sorted({contract.close_time for contract in kalshi_contracts}):
        slug = polymarket_eth_above_slug(close_time)
        for contract in await _fetch_polymarket_eth_event(settings, slug):
            key = (_hour_key(contract.close_time), _threshold_key(contract.threshold))
            polymarket_by_key[key] = contract

    markets: list[CrossMarket] = []
    async with httpx.AsyncClient(base_url=settings.polymarket_host, timeout=10) as clob_client:
        validated = 0
        rejected = 0
        for kalshi_contract in kalshi_contracts:
            matched = _match_polymarket(kalshi_contract, polymarket_by_key, settings)
            if matched is None:
                continue
            if not await _polymarket_book_available(clob_client, matched.yes_asset_id):
                rejected += 1
                continue
            validated += 1
            markets.append(
                CrossMarket(
                    name=(
                        f"eth-hourly-{_hour_key(kalshi_contract.close_time)}-"
                        f"{_threshold_key(kalshi_contract.threshold)}"
                    ),
                    polymarket_yes_asset_id=matched.yes_asset_id,
                    kalshi_ticker=kalshi_contract.ticker,
                    polymarket_tick_size=matched.tick_size,
                    kalshi_inverted=False,
                )
            )
            if len(markets) >= settings.auto_eth_hourly_max_markets:
                break

    print(
        "ETH hourly discovery: "
        f"Kalshi={len(kalshi_contracts)} Polymarket={len(polymarket_by_key)} "
        f"validated={validated} rejected_books={rejected}.",
        flush=True,
    )
    return markets


def polymarket_eth_above_slug(close_time: datetime) -> str:
    local = close_time.astimezone(ET)
    month = local.strftime("%B").lower()
    day = local.day
    year = local.year
    hour = local.strftime("%I").lstrip("0")
    ampm = local.strftime("%p").lower()
    return f"ethereum-above-on-{month}-{day}-{year}-{hour}{ampm}-et"


async def _fetch_kalshi_eth_contracts(settings: CrossSettings) -> list[KalshiEthContract]:
    async with httpx.AsyncClient(base_url=settings.kalshi_host, timeout=20) as client:
        response = await client.get(
            "/markets",
            params={
                "status": "open",
                "series_ticker": "KXETHD",
                "limit": max(settings.auto_eth_hourly_max_markets * 5, 100),
            },
        )
        response.raise_for_status()
        markets = response.json().get("markets", [])

    now = datetime.now(timezone.utc)
    contracts: list[KalshiEthContract] = []
    for market in markets:
        if market.get("strike_type") != "greater":
            continue
        close_time = _parse_datetime(market.get("close_time"))
        if close_time is None:
            continue
        hours_until_close = (close_time - now).total_seconds() / 3600
        if hours_until_close < -0.25 or hours_until_close > settings.auto_eth_hourly_hours_ahead:
            continue
        threshold = _kalshi_effective_threshold(market.get("floor_strike"))
        if threshold is None:
            continue
        ticker = market.get("ticker")
        if ticker:
            contracts.append(KalshiEthContract(str(ticker), close_time, threshold))
    return contracts


async def _fetch_polymarket_eth_event(
    settings: CrossSettings,
    slug: str,
) -> list[PolymarketEthContract]:
    async with httpx.AsyncClient(base_url=settings.polymarket_gamma_host, timeout=20) as client:
        response = await client.get("/events", params={"slug": slug})
        response.raise_for_status()
        events = response.json()
    if not events:
        return []

    contracts: list[PolymarketEthContract] = []
    for market in events[0].get("markets", []):
        if not market.get("active", True) or market.get("closed", False):
            continue
        token_ids = _parse_jsonish_list(market.get("clobTokenIds"))
        if len(token_ids) < 1:
            continue
        threshold = _polymarket_threshold(market)
        close_time = _parse_datetime(market.get("endDate"))
        if threshold is None or close_time is None:
            continue
        tick_size = str(market.get("orderPriceMinTickSize") or "0.01")
        contracts.append(
            PolymarketEthContract(
                yes_asset_id=str(token_ids[0]),
                close_time=close_time,
                threshold=threshold,
                tick_size=tick_size,
            )
        )
    return contracts


def _match_polymarket(
    kalshi: KalshiEthContract,
    polymarket_by_key: dict[tuple[str, Decimal], PolymarketEthContract],
    settings: CrossSettings,
) -> PolymarketEthContract | None:
    hour_key = _hour_key(kalshi.close_time)
    candidates = [
        contract for (contract_hour, _), contract in polymarket_by_key.items() if contract_hour == hour_key
    ]
    if not candidates:
        return None
    return min(
        (
            contract
            for contract in candidates
            if abs(contract.threshold - kalshi.threshold) <= settings.auto_eth_hourly_threshold_tolerance
        ),
        key=lambda contract: abs(contract.threshold - kalshi.threshold),
        default=None,
    )


async def _polymarket_book_available(client: httpx.AsyncClient, asset_id: str) -> bool:
    try:
        response = await client.get("/book", params={"token_id": asset_id})
        return response.status_code == 200
    except httpx.HTTPError:
        return False


def _kalshi_effective_threshold(value) -> Decimal | None:
    threshold = _decimal(value)
    if threshold is None:
        return None
    if threshold % 1 == Decimal("0.99"):
        return threshold + Decimal("0.01")
    return threshold


def _polymarket_threshold(market: dict) -> Decimal | None:
    value = market.get("groupItemTitle")
    if value:
        parsed = _decimal(str(value).replace(",", ""))
        if parsed is not None:
            return parsed
    question = str(market.get("question") or "")
    match = re.search(r"above\s+\$?([0-9][0-9,]*(?:\.[0-9]+)?)", question, re.IGNORECASE)
    if not match:
        return None
    return _decimal(match.group(1).replace(",", ""))


def _hour_key(value: datetime) -> str:
    return value.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0).isoformat()


def _threshold_key(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"))


def _parse_datetime(value) -> datetime | None:
    if not value:
        return None
    try:
        return datetime.fromisoformat(str(value).replace("Z", "+00:00")).astimezone(timezone.utc)
    except ValueError:
        return None


def _decimal(value) -> Decimal | None:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def _parse_jsonish_list(value) -> list:
    if isinstance(value, list):
        return value
    if not value:
        return []
    if isinstance(value, str):
        try:
            parsed = json.loads(value)
            return parsed if isinstance(parsed, list) else []
        except json.JSONDecodeError:
            return []
    return []
