"""Per-screenshot Discord delivery.

The screenshot batch calls one ``ScreenshotDelivery`` instance after
each successful capture, so charts reach Discord as soon as they are
saved instead of waiting for the whole batch to finish.
"""

from __future__ import annotations

import time
from datetime import datetime, timezone
from pathlib import Path

from .client import send


MAX_DELIVERY_ATTEMPTS = 3
MAX_RETRY_SLEEP_SECONDS = 30.0

DELIVERED = "delivered"
FAILED = "failed"
SKIPPED_DUPLICATE = "skipped_duplicate"
PENDING = "pending"
NOT_ATTEMPTED = "not_attempted"

SOURCE_LABELS = {
    "alert": "alert chart",
    "news_database": "news database",
}


def _utc_now() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds").replace(
        "+00:00",
        "Z",
    )


def _status(
    status: str,
    *,
    attempts: int = 0,
    message_id: str | None = None,
    error: str | None = None,
    http_status: int | None = None,
    delivered_at: str | None = None,
) -> dict:

    return {
        "status": status,
        "attempts": attempts,
        "message_id": message_id,
        "http_status": http_status,
        "error": error,
        "delivered_at": delivered_at,
    }


def build_payload(
    entry: dict,
    *,
    filename: str,
) -> dict:
    """Build the Discord message describing one captured chart.

    The exchange, symbol, timeframe and capture timestamp are the
    resolved values loaded in the browser, not the webhook values,
    so a remapped chart reports what was actually captured.
    """

    exchange = entry.get("chart_exchange") or entry.get("exchange")
    symbol = entry.get("chart_symbol") or entry.get("symbol")
    timeframe = entry.get("timeframe")
    captured_at = entry.get("captured_at")

    source = SOURCE_LABELS.get(
        entry.get("source"),
        entry.get("source") or "unknown",
    )

    fields = [
        {
            "name": "Exchange",
            "value": f"`{exchange}`",
            "inline": True,
        },
        {
            "name": "Symbol",
            "value": f"`{symbol}`",
            "inline": True,
        },
        {
            "name": "Timeframe",
            "value": f"`{timeframe}`",
            "inline": True,
        },
        {
            "name": "Captured",
            "value": f"`{captured_at}`",
            "inline": True,
        },
        {
            "name": "Source",
            "value": source,
            "inline": True,
        },
    ]

    if entry.get("remapped"):
        fields.append(
            {
                "name": "Resolved",
                "value": (
                    f"`{entry.get('original_symbol_id')}` → "
                    f"`{entry.get('chart_symbol_id')}`"
                ),
                "inline": False,
            }
        )

    return {
        "content": (
            f"📸 **{exchange}:{symbol} {timeframe}** — chart captured"
        ),
        "embeds": [
            {
                "title": f"{exchange}:{symbol} · {timeframe}",
                "color": 3447003,
                "image": {"url": f"attachment://{filename}"},
                "fields": fields,
                "footer": {"text": entry.get("chart_symbol_id") or ""},
            }
        ],
    }


def _retry_after(response, attempt: int) -> float:
    """Seconds to wait before retrying, from headers or JSON body."""

    value = None

    try:
        body = response.json()

    except Exception:
        body = None

    if isinstance(body, dict):
        value = body.get("retry_after")

    if value is None:
        headers = getattr(response, "headers", None) or {}

        try:
            value = headers.get("Retry-After")

        except Exception:
            value = None

    if value is None:
        # No guidance from Discord: back off gently.
        return float(min(2 ** (attempt - 1), MAX_RETRY_SLEEP_SECONDS))

    try:
        seconds = float(value)

    except (TypeError, ValueError):
        return float(min(2 ** (attempt - 1), MAX_RETRY_SLEEP_SECONDS))

    return max(0.0, min(seconds, MAX_RETRY_SLEEP_SECONDS))


def _is_retryable(error: Exception) -> bool:

    response = getattr(error, "response", None)

    if response is None:
        # Connection reset, timeout, DNS failure: worth one more try.
        return True

    status = getattr(response, "status_code", None)

    if status is None:
        return True

    return status == 429 or 500 <= status < 600


class ScreenshotDelivery:
    """Send captured charts to Discord, one message per chart.

    Instances are per batch: the ``delivered`` set makes a repeat
    delivery of the same resolved chart a no-op, and the counters
    let the batch manifest report delivery separately from capture.
    """

    def __init__(
        self,
        webhook: str,
        *,
        sleep=time.sleep,
        attempts: int = MAX_DELIVERY_ATTEMPTS,
    ):

        self.webhook = webhook
        self._sleep = sleep
        self._attempts = max(1, int(attempts))
        self._delivered: set[str] = set()

        self.delivered = 0
        self.failed = 0
        self.skipped = 0

    def _channel_key(self, entry: dict) -> str:
        """Identity of the chart, independent of the file on disk."""

        return (
            entry.get("chart_symbol_id")
            or entry.get("original_symbol_id")
            or entry.get("filename")
            or ""
        )

    def __call__(
        self,
        entry: dict,
        path: Path,
    ) -> dict:

        key = self._channel_key(entry)

        if key and key in self._delivered:
            self.skipped += 1

            return _status(
                SKIPPED_DUPLICATE,
                error=None,
            )

        path = Path(path)

        if not path.is_file() or path.stat().st_size == 0:
            self.failed += 1

            return _status(
                FAILED,
                error="Screenshot file is missing or empty.",
            )

        payload = build_payload(
            entry,
            filename=path.name,
        )

        last_error = ""
        last_http_status = None

        for attempt in range(1, self._attempts + 1):
            try:
                response = send(
                    webhook=self.webhook,
                    payload=payload,
                    image=str(path),
                )

            except Exception as error:
                last_error = f"{type(error).__name__}: {error}"

                response = getattr(error, "response", None)
                last_http_status = getattr(
                    response,
                    "status_code",
                    None,
                )

                if (
                    attempt >= self._attempts
                    or not _is_retryable(error)
                ):
                    break

                delay = _retry_after(response, attempt) if response is not None else float(
                    min(2 ** (attempt - 1), MAX_RETRY_SLEEP_SECONDS)
                )

                print(
                    "Discord delivery retry for "
                    f"{entry.get('chart_symbol_id')} in "
                    f"{delay:g}s (attempt {attempt}/"
                    f"{self._attempts}): {last_error}",
                    flush=True,
                )

                self._sleep(delay)
                continue

            if key:
                self._delivered.add(key)

            self.delivered += 1

            message_id = None

            if isinstance(response, dict):
                message_id = response.get("id")

            return _status(
                DELIVERED,
                attempts=attempt,
                message_id=message_id,
                http_status=200,
                delivered_at=_utc_now(),
            )

        self.failed += 1

        return _status(
            FAILED,
            attempts=self._attempts,
            error=last_error or "Discord delivery failed.",
            http_status=last_http_status,
        )
