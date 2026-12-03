from __future__ import annotations

import json
import os
from dataclasses import dataclass
from typing import Mapping


# News providers store instrument identifiers that are not always
# valid TradingView chart identifiers. Resolution happens here, at
# chart-capture time only; stored news rows are never rewritten.
#
# Each entry maps an original ``EXCHANGE:SYMBOL`` pair onto the
# TradingView exchange that actually serves that instrument. Every
# default below was verified by loading the chart and confirming a
# rendered symbol (`tests/test_symbols.py` covers the lookup logic).
DEFAULT_SYMBOL_MAP: dict[str, str] = {
    "TVC:SOLUSD": "COINBASE:SOLUSD",
    "TVC:USDIDR": "FX_IDC:USDIDR",
}

SYMBOL_MAP_ENV = "TRADINGVIEW_SYMBOL_MAP"

RESOLUTION_UNCHANGED = "unchanged"
RESOLUTION_MAPPED = "mapped"


@dataclass(frozen=True, slots=True)
class ResolvedSymbol:
    """A chart identity plus the news identifiers it came from."""

    original_exchange: str
    original_symbol: str

    chart_exchange: str
    chart_symbol: str

    resolution: str

    @property
    def original_id(self) -> str:
        return f"{self.original_exchange}:{self.original_symbol}"

    @property
    def chart_id(self) -> str:
        return f"{self.chart_exchange}:{self.chart_symbol}"

    @property
    def remapped(self) -> bool:
        return self.resolution == RESOLUTION_MAPPED

    def to_manifest(self) -> dict:
        return {
            "original_exchange": self.original_exchange,
            "original_symbol": self.original_symbol,
            "original_symbol_id": self.original_id,
            "chart_exchange": self.chart_exchange,
            "chart_symbol": self.chart_symbol,
            "chart_symbol_id": self.chart_id,
            "resolution": self.resolution,
            "remapped": self.remapped,
        }


def normalize_identifier(value: str) -> str:
    """Normalize one exchange or ticker value for comparison."""

    return str(value).strip().upper()


def _parse_symbol_id(value: str, *, field: str) -> tuple[str, str]:
    text = str(value).strip()

    if ":" not in text:
        raise ValueError(
            f"{field} must use the EXCHANGE:SYMBOL format, got {text!r}."
        )

    exchange, symbol = text.split(":", 1)

    exchange = normalize_identifier(exchange)
    symbol = normalize_identifier(symbol)

    if not exchange or not symbol:
        raise ValueError(
            f"{field} must name both an exchange and a symbol, got {text!r}."
        )

    for part in (exchange, symbol):
        if any(character.isspace() for character in part):
            raise ValueError(
                f"{field} must not contain whitespace, got {text!r}."
            )

    return exchange, symbol


def load_symbol_map(
    environ: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Return the configured mapping, defaults overridden by env JSON."""

    environ = os.environ if environ is None else environ

    mapping = dict(DEFAULT_SYMBOL_MAP)

    raw = environ.get(SYMBOL_MAP_ENV, "").strip()

    if not raw:
        return mapping

    try:
        parsed = json.loads(raw)

    except json.JSONDecodeError as error:
        raise ValueError(
            f"{SYMBOL_MAP_ENV} must be valid JSON: {error}"
        ) from error

    if not isinstance(parsed, dict):
        raise ValueError(
            f"{SYMBOL_MAP_ENV} must be a JSON object of "
            "\"EXCHANGE:SYMBOL\": \"EXCHANGE:SYMBOL\" pairs."
        )

    for key, value in parsed.items():
        if not isinstance(value, str):
            raise ValueError(
                f"{SYMBOL_MAP_ENV} value for {key!r} must be a string."
            )

        source_exchange, source_symbol = _parse_symbol_id(
            str(key),
            field=f"{SYMBOL_MAP_ENV} key",
        )
        target = _parse_symbol_id(
            value,
            field=f"{SYMBOL_MAP_ENV} value for {key!r}",
        )

        mapping[
            f"{source_exchange}:{source_symbol}"
        ] = f"{target[0]}:{target[1]}"

    return mapping


def resolve_chart_symbol(
    exchange: str,
    symbol: str,
    mapping: Mapping[str, str] | None = None,
) -> ResolvedSymbol:
    """Map one news identifier onto a TradingView chart identifier."""

    original_exchange = normalize_identifier(exchange)
    original_symbol = normalize_identifier(symbol)

    if not original_exchange or not original_symbol:
        raise ValueError(
            "Cannot resolve an empty exchange or symbol."
        )

    mapping = load_symbol_map() if mapping is None else mapping

    original_id = f"{original_exchange}:{original_symbol}"

    target = mapping.get(original_id)

    if target is None:
        return ResolvedSymbol(
            original_exchange=original_exchange,
            original_symbol=original_symbol,
            chart_exchange=original_exchange,
            chart_symbol=original_symbol,
            resolution=RESOLUTION_UNCHANGED,
        )

    chart_exchange, chart_symbol = _parse_symbol_id(
        target,
        field=f"mapping for {original_id}",
    )

    return ResolvedSymbol(
        original_exchange=original_exchange,
        original_symbol=original_symbol,
        chart_exchange=chart_exchange,
        chart_symbol=chart_symbol,
        resolution=(
            RESOLUTION_UNCHANGED
            if (chart_exchange, chart_symbol)
            == (original_exchange, original_symbol)
            else RESOLUTION_MAPPED
        ),
    )
