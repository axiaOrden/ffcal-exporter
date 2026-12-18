from __future__ import annotations

import json
import os
import time
import traceback
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from browser import create_driver
from config import BASE_DIR, TRADINGVIEW_LAYOUT_ID

from tradingview.news.storage.database import list_symbols

from .capture import open_chart, save_screenshot, wait_for_chart
from .errors import UNKNOWN_FAILURE, classify_failure
from .symbols import (
    DEFAULT_SYMBOL_MAP,
    SYMBOL_MAP_ENV,
    ResolvedSymbol,
    load_symbol_map,
    normalize_identifier,
    resolve_chart_symbol,
)
from .utils import (
    build_batch_dir,
    build_batch_filename,
    build_chart_url,
)


@dataclass(slots=True)
class BatchCaptureResult:

    batch_id: str
    directory: Path
    manifest_path: Path
    original_screenshot: Path | None
    manifest: dict


# Phase timings aggregated into manifest["timings"]. They are
# measurements only; nothing in the pipeline reads them back.
CHART_TIMING_KEYS = (
    "chart_navigation_seconds",
    "chart_readiness_seconds",
    "readiness_wait_seconds",
    "chart_settle_seconds",
    "promo_dismissal_seconds",
    "screenshot_capture_seconds",
    "discord_delivery_seconds",
)

# wait_for_chart() reports phases under its own names; the manifest
# keeps two of them already prefixed with "chart_".
PHASE_TIMING_KEYS = {
    "settle_seconds": "chart_settle_seconds",
}


def _add_timing(bucket: dict, key: str, seconds: float) -> None:
    """Accumulate one measured phase, surviving retries."""

    try:
        value = float(seconds)
    except (TypeError, ValueError):
        return

    bucket[key] = round(bucket.get(key, 0.0) + value, 3)


def _format_seconds(value) -> str:

    return (
        "n/a"
        if value is None
        else f"{float(value):.3f}s"
    )


def _summarize_timings(manifest: dict) -> None:
    """Sum per-chart phases into batch-level timing totals."""

    totals = {key: 0.0 for key in CHART_TIMING_KEYS}

    for entry in manifest["symbols"]:
        for key, value in entry.get("timings", {}).items():
            if key in totals:
                totals[key] += float(value)

    for key, value in totals.items():
        manifest["timings"][key] = round(value, 3)

    manifest["timings"]["per_chart_seconds"] = round(
        totals["chart_readiness_seconds"]
        + totals["chart_navigation_seconds"],
        3,
    )


def _utc_now() -> str:

    return datetime.now(
        timezone.utc
    ).isoformat(timespec="seconds").replace(
        "+00:00",
        "Z",
    )


def _manifest_path(path: Path) -> str:
    """Store paths relative to the project when possible."""

    try:
        return path.resolve().relative_to(
            BASE_DIR.resolve()
        ).as_posix()
    except ValueError:
        return str(path)


def _write_manifest(
    manifest_path: Path,
    manifest: dict,
) -> None:
    """Write atomically so readers never see partial JSON."""

    temporary = manifest_path.with_suffix(
        ".json.tmp"
    )

    temporary.write_text(
        json.dumps(
            manifest,
            indent=2,
            ensure_ascii=False,
        )
        + "\n",
        encoding="utf-8",
    )

    temporary.replace(manifest_path)


def _discover_database_symbols() -> tuple[
    list[tuple[str, str]],
    str | None,
]:
    try:
        return list_symbols(), None

    except Exception as error:
        message = f"{type(error).__name__}: {error}"
        print(
            "Could not read symbols from the news database: "
            f"{message}"
        )
        return [], message


def _load_resolution_map() -> tuple[dict[str, str], str | None]:
    """Load the configured mapping, reporting invalid configuration."""

    try:
        return load_symbol_map(), None

    except ValueError as error:
        message = f"{type(error).__name__}: {error}"

        print(
            "Invalid chart symbol mapping configuration; "
            f"falling back to built-in defaults. {message}"
        )

        return dict(DEFAULT_SYMBOL_MAP), message


def _new_target(
    resolved: ResolvedSymbol,
    *,
    alert,
    source: str,
    filename: str,
    chart_url: str,
) -> dict:

    return {
        # Original news/webhook identifiers, never rewritten.
        "exchange": resolved.original_exchange,
        "symbol": resolved.original_symbol,
        "original_symbol_id": resolved.original_id,
        # Identifier actually loaded in the browser.
        "chart_exchange": resolved.chart_exchange,
        "chart_symbol": resolved.chart_symbol,
        "chart_symbol_id": resolved.chart_id,
        "resolution": resolved.resolution,
        "remapped": resolved.remapped,
        "aliases": [],
        "source": source,
        "timeframe": str(alert.timeframe),
        "chart_url": chart_url,
        "filename": filename,
        "screenshot_path": None,
        "status": "pending",
        "failure_category": None,
        "retryable": None,
        "error": None,
        "errors": [],
        "attempts": 0,
        "verification": {},
        "timings": {},
        "captured_at": None,
        # Delivery is tracked separately from capture: a well
        # captured chart may still fail to upload.
        "discord": {
            "status": "pending",
            "attempts": 0,
            "message_id": None,
            "http_status": None,
            "error": None,
            "delivered_at": None,
        },
    }


def build_targets(
    alert,
    discovered: list[tuple[str, str]],
    *,
    mapping: dict[str, str] | None = None,
) -> list[dict]:
    """Build unique capture targets, resolving chart identifiers.

    The alert chart is always first. Targets are deduplicated by
    their resolved TradingView identifier, and any news pair that
    resolves onto an existing target is recorded as an alias.
    """

    mapping = load_symbol_map() if mapping is None else mapping

    targets: list[dict] = []
    by_chart_id: dict[str, dict] = {}
    filenames: set[str] = set()

    def add(
        exchange: str,
        symbol: str,
        *,
        source: str,
    ) -> None:
        exchange = normalize_identifier(exchange)
        symbol = normalize_identifier(symbol)

        if not exchange or not symbol:
            return

        try:
            resolved = resolve_chart_symbol(
                exchange,
                symbol,
                mapping=mapping,
            )

        except ValueError as error:
            target = {
                "exchange": exchange,
                "symbol": symbol,
                "original_symbol_id": f"{exchange}:{symbol}",
                "chart_exchange": None,
                "chart_symbol": None,
                "chart_symbol_id": None,
                "resolution": "unresolved",
                "remapped": False,
                "aliases": [],
                "source": source,
                "timeframe": str(alert.timeframe),
                "chart_url": None,
                "filename": None,
                "screenshot_path": None,
                "status": "failed",
                "failure_category": "resolution_error",
                "retryable": False,
                "error": f"{type(error).__name__}: {error}",
                "errors": [],
                "attempts": 0,
                "verification": {},
                "timings": {},
                "captured_at": None,
            }

            targets.append(target)

            return

        existing = by_chart_id.get(resolved.chart_id)

        if existing is not None:
            existing["aliases"].append(
                {
                    "exchange": resolved.original_exchange,
                    "symbol": resolved.original_symbol,
                    "symbol_id": resolved.original_id,
                    "source": source,
                    "resolution": resolved.resolution,
                }
            )

            return

        filename = build_batch_filename(
            exchange=resolved.chart_exchange,
            symbol=resolved.chart_symbol,
            timeframe=alert.timeframe,
        )

        if filename in filenames:
            stem = Path(filename).stem
            counter = 2

            while filename in filenames:
                filename = f"{stem}_{counter}.png"
                counter += 1

        filenames.add(filename)

        # The webhook URL is preserved for the primary chart as
        # long as it already points at a valid chart identifier.
        if source == "alert" and not resolved.remapped and not TRADINGVIEW_LAYOUT_ID:
            chart_url = alert.chart_url
        else:
            chart_url = build_chart_url(
                exchange=resolved.chart_exchange,
                symbol=resolved.chart_symbol,
                timeframe=alert.timeframe,
                layout_id=TRADINGVIEW_LAYOUT_ID or None,
            )

        target = _new_target(
            resolved,
            alert=alert,
            source=source,
            filename=filename,
            chart_url=chart_url,
        )

        targets.append(target)
        by_chart_id[resolved.chart_id] = target

    # The webhook symbol is always first, even when it is
    # absent from the news database or needs resolution.
    add(
        alert.exchange,
        alert.symbol,
        source="alert",
    )

    for exchange, symbol in discovered:
        add(
            exchange,
            symbol,
            source="news_database",
        )

    return targets


def _refresh_counts(manifest: dict) -> None:

    entries = manifest["symbols"]

    for entry in entries:
        discord = entry.setdefault(
            "discord",
            {
                "status": "pending",
                "attempts": 0,
                "message_id": None,
                "http_status": None,
                "error": None,
                "delivered_at": None,
            },
        )

        # Nothing was uploaded for a chart that never got captured.
        if (
            entry["status"] != "success"
            and discord.get("status") == "pending"
        ):
            discord["status"] = "not_attempted"

    manifest["screenshot_successes"] = sum(
        1
        for entry in entries
        if entry["status"] == "success"
    )

    manifest["screenshot_failures"] = sum(
        1
        for entry in entries
        if entry["status"] == "failed"
    )

    manifest["discord_delivered"] = sum(
        1
        for entry in entries
        if entry["discord"]["status"] == "delivered"
    )

    manifest["discord_failed"] = sum(
        1
        for entry in entries
        if entry["discord"]["status"] == "failed"
    )

    manifest["discord_skipped"] = sum(
        1
        for entry in entries
        if entry["discord"]["status"] == "skipped_duplicate"
    )

    manifest["discord_not_attempted"] = sum(
        1
        for entry in entries
        if entry["discord"]["status"] == "not_attempted"
    )

    categories: dict[str, int] = {}

    for entry in entries:
        if entry["status"] == "success":
            continue

        category = entry.get("failure_category") or UNKNOWN_FAILURE
        categories[category] = categories.get(category, 0) + 1

    manifest["failure_categories"] = categories


def _fail_pending(
    entries: list[dict],
    message: str,
) -> None:

    for entry in entries:
        if entry["status"] != "pending":
            continue

        entry["status"] = "failed"
        entry["failure_category"] = "not_attempted"
        entry["retryable"] = False
        entry["error"] = message
        entry["errors"].append(
            {
                "attempt": entry["attempts"] + 1,
                "category": "not_attempted",
                "message": message,
                "retryable": False,
            }
        )


def _capture_target(
    driver,
    entry: dict,
    directory: Path,
    *,
    timeout: int,
    settle_time: float,
    max_attempts: int,
    deliver=None,
) -> str | None:
    """Capture one target.

    Returns an abort message when the browser session itself died,
    because every remaining symbol would fail the same way.
    """

    output = directory / entry["filename"]

    for attempt in range(
        1,
        max_attempts + 1,
    ):
        entry["attempts"] = attempt

        try:
            output.unlink(
                missing_ok=True
            )

            navigation_started = time.monotonic()

            open_chart(
                driver,
                entry["chart_url"],
            )

            _add_timing(
                entry["timings"],
                "chart_navigation_seconds",
                time.monotonic() - navigation_started,
            )

            phase_timings: dict = {}
            readiness_started = time.monotonic()

            verification = wait_for_chart(
                driver,
                timeout=timeout,
                settle_time=settle_time,
                exchange=entry["chart_exchange"],
                symbol=entry["chart_symbol"],
                timeframe=entry["timeframe"],
                timings=phase_timings,
            )

            _add_timing(
                entry["timings"],
                "chart_readiness_seconds",
                time.monotonic() - readiness_started,
            )

            for key, value in phase_timings.items():
                _add_timing(
                    entry["timings"],
                    PHASE_TIMING_KEYS.get(key, key),
                    value,
                )

            screenshot_started = time.monotonic()

            save_screenshot(
                driver,
                output,
            )

            _add_timing(
                entry["timings"],
                "screenshot_capture_seconds",
                time.monotonic() - screenshot_started,
            )

            if (
                not output.is_file()
                or output.stat().st_size == 0
            ):
                raise RuntimeError(
                    "Chromium did not produce a screenshot file."
                )

            entry["status"] = "success"
            entry["error"] = None
            entry["failure_category"] = None
            entry["retryable"] = None
            entry["verification"] = verification
            entry["screenshot_path"] = _manifest_path(
                output
            )
            entry["captured_at"] = _utc_now()

            print(
                f"Captured {entry['chart_symbol_id']}"
                f" (from {entry['original_symbol_id']})"
                f" -> {output}",
                flush=True,
            )

            # Send the chart now rather than after the batch: a slow
            # upload must not delay the remaining captures, and a
            # failed upload must not fail the capture.
            if deliver is not None:
                delivery_started = time.monotonic()

                try:
                    entry["discord"] = deliver(entry, output)

                except Exception as error:
                    entry["discord"] = {
                        "status": "failed",
                        "attempts": 0,
                        "message_id": None,
                        "http_status": None,
                        "error": (
                            f"{type(error).__name__}: {error}"
                        ),
                        "delivered_at": None,
                    }

                _add_timing(
                    entry["timings"],
                    "discord_delivery_seconds",
                    time.monotonic() - delivery_started,
                )

                discord = entry["discord"]

                print(
                    f"Discord {discord['status']} for "
                    f"{entry['chart_symbol_id']}"
                    + (
                        f": {discord['error']}"
                        if discord.get("error")
                        else ""
                    ),
                    flush=True,
                )

            return None

        except Exception as error:
            info = classify_failure(error)

            entry["failure_category"] = info.category
            entry["retryable"] = info.retryable
            entry["error"] = info.detail
            entry["errors"].append(
                {
                    "attempt": attempt,
                    "category": info.category,
                    "message": info.detail,
                    "retryable": info.retryable,
                }
            )

            try:
                output.unlink(
                    missing_ok=True
                )
            except OSError:
                pass

            print(
                f"Screenshot failed for "
                f"{entry['chart_symbol_id']} "
                f"(attempt {attempt}/{max_attempts}, "
                f"{info.category}, "
                f"retryable={info.retryable}): "
                f"{info.detail}",
                flush=True,
            )

            if info.fatal:
                entry["status"] = "failed"
                entry["screenshot_path"] = None

                return (
                    "Browser session failed during "
                    f"{entry['chart_symbol_id']}: "
                    f"{info.detail}"
                )

            if not info.retryable:
                break

            if attempt < max_attempts:
                time.sleep(
                    min(attempt * 2, 5)
                )

    entry["status"] = "failed"
    entry["screenshot_path"] = None

    return None


def capture_market_batch(
    alert,
    *,
    headless: bool = True,
    timeout: int = 75,
    settle_time: float = 8,
    max_attempts: int = 2,
    deliver=None,
) -> BatchCaptureResult:
    """Capture the alert chart and every news database market.

    ``deliver`` is called as ``deliver(entry, path)`` immediately
    after each successful capture and returns the delivery status
    stored in the manifest. It must not raise; if it does anyway,
    the chart is still recorded as captured.
    """

    started_at = _utc_now()
    started_monotonic = time.monotonic()

    batch_id = (
        datetime.now(timezone.utc).strftime(
            "%Y%m%d_%H%M%S"
        )
        + "_"
        + uuid4().hex[:8]
    )

    directory = build_batch_dir(batch_id)
    directory.mkdir(
        parents=True,
        exist_ok=True,
    )

    manifest_path = directory / "manifest.json"

    discovery_started = time.monotonic()

    discovered, discovery_error = (
        _discover_database_symbols()
    )

    database_read_seconds = (
        time.monotonic() - discovery_started
    )

    build_started = time.monotonic()

    mapping, resolution_error = _load_resolution_map()

    targets = build_targets(
        alert,
        discovered,
        mapping=mapping,
    )

    target_build_seconds = (
        time.monotonic() - build_started
    )

    primary = targets[0] if targets else None

    manifest = {
        "batch_id": batch_id,
        "original_alert": {
            "symbol": normalize_identifier(alert.symbol),
            "exchange": normalize_identifier(alert.exchange),
            "symbol_id": (
                f"{normalize_identifier(alert.exchange)}:"
                f"{normalize_identifier(alert.symbol)}"
            ),
            "chart_symbol": (
                primary["chart_symbol"] if primary else None
            ),
            "chart_exchange": (
                primary["chart_exchange"] if primary else None
            ),
            "chart_symbol_id": (
                primary["chart_symbol_id"] if primary else None
            ),
            "resolution": (
                primary["resolution"] if primary else None
            ),
            "remapped": (
                primary["remapped"] if primary else None
            ),
        },
        "original_symbol": normalize_identifier(alert.symbol),
        "original_exchange": normalize_identifier(alert.exchange),
        "original_chart_symbol_id": (
            primary["chart_symbol_id"] if primary else None
        ),
        "alert_timeframe": str(alert.timeframe),
        "timeframe": str(alert.timeframe),
        "alert_timestamp": alert.candle_time,
        "original_chart_url": alert.chart_url,
        "started_at": started_at,
        "completed_at": None,
        "duration_seconds": None,
        "status": "running",
        "database_symbols": len(discovered),
        "symbols_discovered": len(targets),
        "symbols_total": len(targets),
        "symbols_deduplicated": max(
            0,
            (1 + len(discovered)) - len(targets),
        ),
        "screenshot_successes": 0,
        "screenshot_failures": 0,
        "discord_delivered": 0,
        "discord_failed": 0,
        "discord_skipped": 0,
        "discord_not_attempted": 0,
        "failure_categories": {},
        "timings": {
            "database_read_seconds": round(
                database_read_seconds,
                3,
            ),
            "target_build_seconds": round(
                target_build_seconds,
                3,
            ),
            "profile_lock_wait_seconds": None,
            "browser_start_seconds": None,
            "chart_navigation_seconds": 0.0,
            "chart_readiness_seconds": 0.0,
            "readiness_wait_seconds": 0.0,
            "chart_settle_seconds": 0.0,
            "promo_dismissal_seconds": 0.0,
            "screenshot_capture_seconds": 0.0,
            "discord_delivery_seconds": 0.0,
            "per_chart_seconds": 0.0,
            "browser_shutdown_seconds": None,
            "batch_total_seconds": None,
        },
        "symbol_mapping": {
            "source": (
                "environment"
                if resolution_error is None
                and mapping != DEFAULT_SYMBOL_MAP
                else "default"
            ),
            "env_var": SYMBOL_MAP_ENV,
            "resolved": {
                key: value
                for key, value in sorted(mapping.items())
            },
        },
        "resolution_error": resolution_error,
        "discovery_error": discovery_error,
        "error": None,
        "symbols": targets,
    }

    _write_manifest(
        manifest_path,
        manifest,
    )

    print(
        f"Screenshot batch {batch_id}: "
        f"{len(targets)} unique charts "
        f"({manifest['symbols_deduplicated']} deduplicated)",
        flush=True,
    )

    driver = None

    try:
        try:
            driver = create_driver(
                attach=False,
                headless=headless,
                timings=manifest["timings"],
            )

        except Exception as error:
            info = classify_failure(error)

            message = (
                "Browser startup failed "
                f"({info.category}): {info.detail}"
            )

            manifest["error"] = message
            _fail_pending(
                targets,
                message,
            )

            print(message)

        if driver is not None:
            for entry in targets:
                if entry["status"] != "pending":
                    _refresh_counts(manifest)
                    _write_manifest(manifest_path, manifest)
                    continue

                abort_message = _capture_target(
                    driver,
                    entry,
                    directory,
                    timeout=timeout,
                    settle_time=settle_time,
                    max_attempts=max_attempts,
                    deliver=deliver,
                )

                _refresh_counts(manifest)

                _write_manifest(
                    manifest_path,
                    manifest,
                )

                if abort_message:
                    manifest["error"] = (
                        "Batch aborted: " + abort_message
                    )

                    _fail_pending(
                        targets,
                        manifest["error"],
                    )

                    print(manifest["error"])
                    break

    except Exception as error:
        message = (
            "Screenshot batch aborted: "
            f"{type(error).__name__}: {error}"
        )

        manifest["error"] = message
        _fail_pending(
            targets,
            message,
        )

        traceback.print_exc()

    finally:
        if driver is not None:
            shutdown_started = time.monotonic()

            try:
                driver.quit()

            except Exception as error:
                print(
                    "Could not close the screenshot browser: "
                    f"{type(error).__name__}: {error}"
                )

            finally:
                manifest["timings"][
                    "browser_shutdown_seconds"
                ] = round(
                    time.monotonic() - shutdown_started,
                    3,
                )

        _fail_pending(
            targets,
            manifest["error"]
            or "Screenshot batch ended before this symbol was captured.",
        )

        _refresh_counts(manifest)

        manifest["completed_at"] = _utc_now()
        manifest["duration_seconds"] = round(
            time.monotonic() - started_monotonic,
            2,
        )

        _summarize_timings(manifest)

        manifest["timings"]["batch_total_seconds"] = (
            manifest["duration_seconds"]
        )

        if (
            targets
            and manifest["screenshot_successes"]
            == len(targets)
        ):
            manifest["status"] = "completed"

        elif manifest["screenshot_successes"]:
            manifest["status"] = "partial"

        else:
            manifest["status"] = "failed"

        _write_manifest(
            manifest_path,
            manifest,
        )

        print(
            f"Screenshot batch {batch_id}: "
            f"{manifest['screenshot_successes']} succeeded, "
            f"{manifest['screenshot_failures']} failed "
            f"in {manifest['duration_seconds']}s",
            flush=True,
        )

        print(
            f"Discord batch {batch_id}: "
            f"{manifest['discord_delivered']} delivered, "
            f"{manifest['discord_failed']} failed, "
            f"{manifest['discord_skipped']} duplicate(s) skipped",
            flush=True,
        )

        timings = manifest["timings"]

        print(
            "[timing] batch="
            f"{batch_id} pid={os.getpid()} "
            "profile_lock_wait="
            f"{_format_seconds(timings['profile_lock_wait_seconds'])} "
            "browser_start="
            f"{_format_seconds(timings['browser_start_seconds'])} "
            "navigation="
            f"{_format_seconds(timings['chart_navigation_seconds'])} "
            "readiness="
            f"{_format_seconds(timings['chart_readiness_seconds'])} "
            "settle="
            f"{_format_seconds(timings['chart_settle_seconds'])} "
            "promo_dismissal="
            f"{_format_seconds(timings['promo_dismissal_seconds'])} "
            "screenshot="
            f"{_format_seconds(timings['screenshot_capture_seconds'])} "
            "discord="
            f"{_format_seconds(timings['discord_delivery_seconds'])} "
            "shutdown="
            f"{_format_seconds(timings['browser_shutdown_seconds'])} "
            "total="
            f"{_format_seconds(timings['batch_total_seconds'])}",
            flush=True,
        )

    original_entry = targets[0] if targets else None

    original_screenshot = None

    if (
        original_entry is not None
        and original_entry["status"] == "success"
    ):
        original_screenshot = (
            directory / original_entry["filename"]
        )

    return BatchCaptureResult(
        batch_id=batch_id,
        directory=directory,
        manifest_path=manifest_path,
        original_screenshot=original_screenshot,
        manifest=manifest,
    )
