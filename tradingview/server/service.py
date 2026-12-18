import atexit
import os
import signal
import threading
import time
import logging

import requests
from concurrent.futures import (
    Future,
    ThreadPoolExecutor,
    wait as wait_for_futures,
)

from config import (
    ANALYTICS_ENABLED,
    ANALYTICS_NEWS_LIMIT,
    ANALYTICS_VISION,
    DISCORD_WEBHOOK,
)

from agent.config import MODEL
from agent.service import analyze_signal

from tradingview.chart.batch import capture_market_batch

from tradingview.discord.client import send
from tradingview.discord.delivery import ScreenshotDelivery

from tradingview.news.service import update_news
from tradingview.news.analysis import get_latest_news

from tradingview.webhook.parser import parse_alert


#
# Work queues
#
# All screenshot batches and all news jobs share one authenticated
# Chromium profile, so each queue runs one job at a time. Queues are
# in-memory and per process:
#
# * A queued alert is lost if the process is killed with SIGKILL,
#   and it is not shared between Gunicorn workers. Cross-process
#   safety for the browser profile comes from the flock in
#   browser.py, not from these queues.
# * Do not run Gunicorn with --preload: these executors are created
#   at import time and threads do not survive a fork.
# * On normal shutdown the registered drain below waits for queued
#   work and prints anything that could not finish.
#

SCREENSHOT_EXECUTOR = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="screenshot-worker",
)

NEWS_EXECUTOR = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="news-worker",
)

ANALYTICS_EXECUTOR = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="analytics-worker",
)

EXECUTORS = (
    SCREENSHOT_EXECUTOR,
    NEWS_EXECUTOR,
    ANALYTICS_EXECUTOR,
)

SHUTDOWN_GRACE_SECONDS = float(
    os.getenv("SHUTDOWN_GRACE_SECONDS", "60")
)

_PENDING_FUTURES: set[Future] = set()
_PENDING_LOCK = threading.Lock()
_SHUTDOWN_LOCK = threading.Lock()
_SHUTDOWN_STARTED = False
_HOOKS_INSTALLED = False


def submit(executor: ThreadPoolExecutor, function, *args, **kwargs) -> Future:
    """Submit tracked work so shutdown can report what was lost."""

    try:
        future = executor.submit(function, *args, **kwargs)

    except RuntimeError as error:
        raise RuntimeError(
            "The service is shutting down; the alert was not "
            "queued for processing."
        ) from error

    with _PENDING_LOCK:
        _PENDING_FUTURES.add(future)

    future.add_done_callback(_forget_future)

    return future


def _forget_future(future: Future) -> None:

    with _PENDING_LOCK:
        _PENDING_FUTURES.discard(future)


def drain_executors(
    timeout: float | None = None,
) -> dict:
    """Wait for queued alert work before the process exits.

    Best effort: work still unfinished when the grace period ends
    is reported by name, never dropped silently.
    """

    timeout = (
        SHUTDOWN_GRACE_SECONDS
        if timeout is None
        else timeout
    )

    with _PENDING_LOCK:
        pending = set(_PENDING_FUTURES)

    if pending:
        print(
            f"Shutdown: waiting up to {timeout:g}s for "
            f"{len(pending)} queued alert job(s).",
            flush=True,
        )

        _, unfinished = wait_for_futures(
            pending,
            timeout=timeout,
        )

    else:
        unfinished = set()

    for future in unfinished:
        print(
            "Shutdown: alert job still running after the grace "
            f"period: {future!r}",
            flush=True,
        )

    for executor in EXECUTORS:
        executor.shutdown(
            wait=False,
            cancel_futures=False,
        )

    return {
        "finished": len(pending) - len(unfinished),
        "unfinished": len(unfinished),
    }


def shutdown_workers() -> None:
    """Idempotent drain used by interpreter and server shutdown."""

    global _SHUTDOWN_STARTED

    with _SHUTDOWN_LOCK:
        if _SHUTDOWN_STARTED:
            return

        _SHUTDOWN_STARTED = True

    drain_executors()


def _handle_shutdown_signal(signum, frame):
    """Drain queued work, then let the process exit."""

    print(
        f"Received signal {signum}; draining queued work "
        "before exit.",
        flush=True,
    )

    shutdown_workers()

    raise SystemExit(0)


def install_shutdown_hooks() -> None:
    """Drain queued work on normal server shutdown.

    SIGTERM/SIGINT are handled explicitly because CPython joins the
    (non-daemon) executor threads before running atexit handlers, so
    an atexit-only hook cannot report or bound the drain. The atexit
    registration remains as a backstop.

    Under Gunicorn these handlers replace the worker's own SIGTERM
    handler: the worker drains first and then raises SystemExit, so
    the drain is bounded by SHUTDOWN_GRACE_SECONDS and by the
    supervisor's own grace period (``--graceful-timeout``). Gunicorn
    reaps the worker normally afterwards. ``gunicorn.conf.py`` calls
    this again from ``post_worker_init`` because Gunicorn's signal
    setup order differs between releases.

    A supervisor that SIGKILLs the process still loses queued work,
    and a SIGKILLed worker leaves its manifest at ``status=running``;
    keep the supervisor's grace period longer than
    SHUTDOWN_GRACE_SECONDS.
    """

    global _HOOKS_INSTALLED

    with _SHUTDOWN_LOCK:
        first_run = not _HOOKS_INSTALLED
        _HOOKS_INSTALLED = True

    if first_run:
        atexit.register(shutdown_workers)

    # Signal handlers are (re)installed on every call: a server that
    # sets its own handlers after importing the app would otherwise
    # silently bypass the drain.
    if threading.current_thread() is not threading.main_thread():
        return

    for signum in (signal.SIGINT, signal.SIGTERM):
        try:
            signal.signal(
                signum,
                _handle_shutdown_signal,
            )

        except (ValueError, OSError):
            # Signals can only be installed in the main thread of
            # the main interpreter; embedded servers may refuse.
            pass


def process_alert(payload: dict) -> dict:

    received_at = time.monotonic()

    alert = parse_alert(payload)

    #
    # Priority 1
    #

    # Forwarding is independent of capture: a Discord outage or missing
    # webhook must not prevent the chart from being saved locally.
    forwarding_status = "sent"
    try:
        send(
            webhook=DISCORD_WEBHOOK,
            payload=payload,
        )
    except (requests.RequestException, RuntimeError) as error:
        forwarding_status = "failed"
        # Request exceptions can contain the secret webhook URL.
        logging.getLogger(__name__).warning(
            "Initial Discord alert forwarding failed (%s); "
            "continuing with screenshot processing.",
            type(error).__name__,
        )

    #
    # Priority 2
    #

    screenshot_future = submit(
        SCREENSHOT_EXECUTOR,
        process_screenshot,
        alert,
        received_at,
    )

    #
    # Priority 3
    #
    # News runs only after the screenshot batch has closed its
    # browser session, so scraping never delays the chart captures
    # that share the same Chromium profile.
    #

    news_future = submit(
        NEWS_EXECUTOR,
        process_news,
        symbol=alert.symbol,
        exchange=alert.exchange,
        timeframe=alert.timeframe,
        chart_url=alert.chart_url,
        received_at=received_at,
        after=screenshot_future,
    )

    #
    # Priority 4
    #

    if ANALYTICS_ENABLED:
        submit(
            ANALYTICS_EXECUTOR,
            process_analytics,
            alert=alert,
            screenshot_future=screenshot_future,
            news_future=news_future,
        )

    print(
        f"[timing] webhook accepted pid={os.getpid()} "
        f"{alert.exchange}:{alert.symbol} in "
        f"{round(time.monotonic() - received_at, 3)}s",
        flush=True,
    )

    return {
        "status": "accepted",
        "symbol": alert.symbol,
        "exchange": alert.exchange,
        "timeframe": alert.timeframe,
        "chart_url": alert.chart_url,
        "discord_alert": {"status": forwarding_status},
        "screenshot": {
            "status": "processing",
        },
        "news": {
            "status": "processing",
        },
        "analytics": {
            "status": (
                "processing"
                if ANALYTICS_ENABLED
                else "disabled"
            ),
            "vision": ANALYTICS_VISION,
        },
    }


def process_screenshot(
    alert,
    received_at: float | None = None,
):

    queued_at = time.monotonic()

    try:

        delivery = None

        if DISCORD_WEBHOOK:
            delivery = ScreenshotDelivery(DISCORD_WEBHOOK)

        else:
            print(
                "DISCORD_WEBHOOK is not configured; screenshots "
                "are saved locally but not forwarded.",
                flush=True,
            )

        # Every captured chart is delivered from inside the batch,
        # immediately after its own capture.
        batch = capture_market_batch(
            alert,
            headless=True,
            deliver=delivery,
        )

        screenshot = batch.original_screenshot

        if received_at is not None:
            print(
                f"[timing] screenshot batch={batch.batch_id} "
                f"queued={round(queued_at - received_at, 3)}s "
                f"run={batch.manifest['duration_seconds']}s "
                f"webhook_to_batch="
                f"{round(time.monotonic() - received_at, 3)}s",
                flush=True,
            )

        print(
            f"Screenshot batch {batch.batch_id}: "
            f"{batch.manifest['discord_delivered']} screenshot(s) "
            f"delivered to Discord, "
            f"{batch.manifest['discord_failed']} failed, "
            f"{batch.manifest['discord_not_attempted']} not sent",
            flush=True,
        )

        if screenshot is None:
            print(
                "Original alert screenshot failed; no chart "
                "image represents the alert.",
                flush=True,
            )

        return screenshot

    except Exception:

        import traceback

        traceback.print_exc()
        return None

def process_news(
    *,
    symbol: str,
    exchange: str,
    timeframe: str,
    chart_url: str,
    received_at: float | None = None,
    after: Future | None = None,
) -> None:

    queued_at = time.monotonic()

    if after is not None:
        try:
            # The screenshot batch owns the shared browser profile.
            after.result()

        except Exception:
            # A failed capture must not block the news pipeline.
            pass

    started_at = time.monotonic()

    try:
        result = update_news(
            symbol=symbol,
            exchange=exchange,
        )

        send_news_result(
            symbol=symbol,
            exchange=exchange,
            timeframe=timeframe,
            chart_url=chart_url,
            result=result,
        )

        timings = (
            f" queued={round(queued_at - received_at, 3)}s"
            if received_at is not None
            else ""
        )

        print(
            f"[timing] news {exchange}:{symbol}"
            f"{timings} waited="
            f"{round(started_at - queued_at, 3)}s run="
            f"{round(time.monotonic() - started_at, 3)}s",
            flush=True,
        )

        return result

    except Exception as error:
        print(
            f"News update failed for "
            f"{exchange}:{symbol}: {error}"
        )
        return None


def process_analytics(
    *,
    alert,
    screenshot_future: Future,
    news_future: Future,
) -> None:
    started_at = time.monotonic()

    try:
        # Priority 4 starts only after the upstream work has settled.
        news_future.result()
        screenshot = screenshot_future.result()

        upstream_seconds = round(
            time.monotonic() - started_at,
            3,
        )

        news = get_latest_news(
            alert.symbol,
            alert.exchange,
            ANALYTICS_NEWS_LIMIT,
        )

        model = os.getenv("LMSTUDIO_MODEL", MODEL)
        use_vision = ANALYTICS_VISION and screenshot is not None

        response = analyze_signal(
            alert={
                "symbol": alert.symbol,
                "exchange": alert.exchange,
                "timeframe": alert.timeframe,
                "direction": alert.direction,
                "signal": alert.signal,
                "candle_time": alert.candle_time,
                "open": alert.open,
                "high": alert.high,
                "low": alert.low,
                "close": alert.close,
                "volume": alert.volume,
                "vwap": alert.vwap,
            },
            news=news,
            screenshot=screenshot if use_vision else None,
            model=model,
            supports_vision=use_vision,
        )

        send_analytics_result(
            alert=alert,
            analysis=response.raw,
            model=model,
            vision=use_vision,
        )

        print(
            f"[timing] analytics {alert.exchange}:{alert.symbol} "
            f"upstream_wait={upstream_seconds}s "
            f"analysis={round(time.monotonic() - started_at - upstream_seconds, 3)}s "
            f"total={round(time.monotonic() - started_at, 3)}s",
            flush=True,
        )

    except Exception as error:
        print(
            f"Analytics failed for "
            f"{alert.exchange}:{alert.symbol}: {error}"
        )


def send_analytics_result(
    *, alert, analysis: str, model: str, vision: bool
) -> None:
    analysis = analysis.strip()
    if not analysis:
        raise RuntimeError("Refusing to send an empty analytics result.")

    header = (
        f"🧠 **AI Analytics — "
        f"{alert.exchange}:{alert.symbol} {alert.timeframe}**\n"
        f"Model: `{model}` | Vision: "
        f"`{'yes' if vision else 'no'}`\n\n"
    )

    chunks = split_discord_message(
        analysis,
        first_limit=2000 - len(header),
    )

    for index, chunk in enumerate(chunks):
        content = header + chunk if index == 0 else chunk
        send(
            webhook=DISCORD_WEBHOOK,
            payload={"content": content},
        )


def split_discord_message(
    text: str,
    *,
    first_limit: int,
    continuation_limit: int = 2000,
) -> list[str]:
    """Split Markdown without escaping it or cutting words when possible."""
    chunks = []
    remaining = text.strip()
    limit = first_limit

    while remaining:
        if len(remaining) <= limit:
            chunks.append(remaining)
            break

        split_at = remaining.rfind("\n\n", 0, limit + 1)
        if split_at < limit // 2:
            split_at = remaining.rfind("\n", 0, limit + 1)
        if split_at < limit // 2:
            split_at = remaining.rfind(" ", 0, limit + 1)
        if split_at <= 0:
            split_at = limit

        chunks.append(remaining[:split_at].rstrip())
        remaining = remaining[split_at:].lstrip()
        limit = continuation_limit

    return chunks


def send_news_result(
    *,
    symbol: str,
    exchange: str,
    timeframe: str,
    chart_url: str,
    result: dict,
) -> None:

    saved = result.get("saved", 0)
    skipped = result.get("skipped", 0)
    failed = result.get("failed", 0)
    total = result.get("total", 0)

    new_articles = result.get(
        "new_articles",
        [],
    )

    if new_articles:
        article_lines = "\n".join(
            f"• [{article['provider']}] "
            f"{article['title']}"
            for article in new_articles[:10]
        )
    else:
        article_lines = (
            "No new articles were found. "
            "Existing entries were skipped."
        )

    payload = {
        "content": (
            f"📰 **News Update — "
            f"{exchange}:{symbol} {timeframe}**"
        ),
        "embeds": [
            {
                "title": (
                    f"Latest news for {symbol}"
                ),
                "url": chart_url,
                "color": 3447003,
                "description": article_lines,
                "fields": [
                    {
                        "name": "Headers",
                        "value": str(total),
                        "inline": True,
                    },
                    {
                        "name": "New",
                        "value": str(saved),
                        "inline": True,
                    },
                    {
                        "name": "Existing",
                        "value": str(skipped),
                        "inline": True,
                    },
                    {
                        "name": "Failed",
                        "value": str(failed),
                        "inline": True,
                    },
                ],
            }
        ],
    }

    send(
        webhook=DISCORD_WEBHOOK,
        payload=payload,
    )
