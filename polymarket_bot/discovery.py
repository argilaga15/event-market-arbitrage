from __future__ import annotations

import json
from decimal import Decimal, InvalidOperation

import httpx

from .config import MarketPair, Settings


async def resolve_markets(settings: Settings) -> list[MarketPair]:
    if settings.markets:
        return settings.markets
    if not settings.auto_discover_markets:
        return []
    return await discover_markets(settings)


async def discover_markets(settings: Settings) -> list[MarketPair]:
    raw_markets = []
    async with httpx.AsyncClient(base_url=settings.gamma_host, timeout=20) as client:
        page_size = min(max(settings.auto_discover_limit, 1), 100)
        scan_limit = max(settings.auto_discover_limit * 3, page_size)
        for offset in range(0, scan_limit, page_size):
            params = {
                "active": "true",
                "closed": "false",
                "limit": page_size,
                "offset": offset,
            }
            if settings.auto_discover_query:
                params["q"] = settings.auto_discover_query
            response = await client.get("/markets", params=params)
            response.raise_for_status()
            page = _extract_markets(response.json())
            if not page:
                break
            raw_markets.extend(page)

    markets = []
    for raw in raw_markets:
        pair = _market_pair_from_gamma(raw, settings)
        if pair is not None:
            markets.append(pair)
        if len(markets) >= settings.auto_discover_limit:
            break
    print(
        f"Auto-discovery scanned {len(raw_markets)} Gamma markets and kept {len(markets)}.",
        flush=True,
    )
    return markets[: settings.auto_discover_limit]


def _extract_markets(payload) -> list[dict]:
    if isinstance(payload, list):
        return [item for item in payload if isinstance(item, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("markets", "data", "items", "results"):
        value = payload.get(key)
        if isinstance(value, list):
            return [item for item in value if isinstance(item, dict)]
    return []


def _market_pair_from_gamma(raw: dict, settings: Settings) -> MarketPair | None:
    if not raw.get("active", True) or raw.get("closed", False):
        return None
    if not _truthy(raw.get("enableOrderBook", True)):
        return None

    slug = str(raw.get("slug") or raw.get("id") or "market")
    if settings.auto_discover_slug_contains:
        if settings.auto_discover_slug_contains.lower() not in slug.lower():
            return None
    if settings.auto_discover_category:
        category = str(raw.get("category") or "")
        if settings.auto_discover_category.lower() != category.lower():
            return None

    if _decimal(raw.get("liquidityNum", raw.get("liquidity", "0"))) < settings.auto_discover_min_liquidity:
        return None
    if _decimal(raw.get("volumeNum", raw.get("volume", "0"))) < settings.auto_discover_min_volume:
        return None
    if settings.auto_discover_max_spread is not None:
        spread = _decimal(raw.get("spread", "0"))
        if spread > settings.auto_discover_max_spread:
            return None

    token_ids = _parse_jsonish_list(raw.get("clobTokenIds"))
    outcomes = _parse_jsonish_list(raw.get("outcomes"))
    if len(token_ids) != 2 or len(outcomes) != 2:
        return None

    neg_risk = _truthy(raw.get("negRisk", raw.get("negRiskOther", False)))
    if neg_risk and not settings.auto_discover_include_neg_risk:
        return None

    tick_size = str(raw.get("orderPriceMinTickSize") or raw.get("minimumTickSize") or "0.01")
    return MarketPair(
        name=slug,
        yes_asset_id=str(token_ids[0]),
        no_asset_id=str(token_ids[1]),
        tick_size=tick_size,
        neg_risk=neg_risk,
    )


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


def _decimal(value) -> Decimal:
    try:
        return Decimal(str(value or "0"))
    except (InvalidOperation, ValueError):
        return Decimal("0")


def _truthy(value) -> bool:
    if isinstance(value, bool):
        return value
    if value is None:
        return False
    return str(value).strip().lower() in {"1", "true", "yes", "y", "on"}
