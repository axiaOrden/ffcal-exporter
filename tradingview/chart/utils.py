from __future__ import annotations

import re
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import quote


SCREENSHOT_DIR = (
    Path(__file__).resolve().parent
    / "screenshots"
)


def build_chart_url(
    *,
    exchange: str,
    symbol: str,
    timeframe: str,
    layout_id: str | None = None,
) -> str:

    full_symbol = quote(
        f"{exchange.upper()}:{symbol.upper()}",
        safe="",
    )

    if layout_id:
        base_url = (
            f"https://www.tradingview.com/chart/"
            f"{layout_id}/"
        )
    else:
        base_url = (
            "https://www.tradingview.com/chart/"
        )

    return (
        f"{base_url}"
        f"?symbol={full_symbol}"
        f"&interval={timeframe}"
    )


def build_filename(
    *,
    exchange: str,
    symbol: str,
    timeframe: str,
) -> Path:

    SCREENSHOT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    safe_exchange = re.sub(
        r"[^A-Za-z0-9._-]+",
        "_",
        exchange.upper(),
    )

    safe_symbol = re.sub(
        r"[^A-Za-z0-9._-]+",
        "_",
        symbol.upper(),
    )

    safe_timeframe = re.sub(
        r"[^A-Za-z0-9._-]+",
        "_",
        str(timeframe),
    )

    timestamp = datetime.now(
        timezone.utc
    ).strftime("%Y%m%d_%H%M%S")

    return (
        SCREENSHOT_DIR
        / (
            f"{safe_exchange}_"
            f"{safe_symbol}_"
            f"{safe_timeframe}_"
            f"{timestamp}.png"
        )
    )