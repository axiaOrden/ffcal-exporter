import os
from concurrent.futures import Future, ThreadPoolExecutor

from config import (
    ANALYTICS_ENABLED,
    ANALYTICS_NEWS_LIMIT,
    ANALYTICS_VISION,
    DISCORD_WEBHOOK,
)

from agent.config import MODEL
from agent.service import analyze_signal

from tradingview.chart.capture import capture_chart
from tradingview.chart.utils import build_filename

from tradingview.discord.client import send

from tradingview.news.service import update_news
from tradingview.news.analysis import get_latest_news

from tradingview.webhook.parser import parse_alert


SCREENSHOT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2,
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


def process_alert(payload: dict) -> dict:

    alert = parse_alert(payload)

    #
    # Priority 1
    #

    send(
        webhook=DISCORD_WEBHOOK,
        payload=payload,
    )

    #
    # Priority 2
    #

    screenshot_future = SCREENSHOT_EXECUTOR.submit(
        process_screenshot,
        alert,
    )

    #
    # Priority 3
    #

    news_future = NEWS_EXECUTOR.submit(
        process_news,
        symbol=alert.symbol,
        exchange=alert.exchange,
        timeframe=alert.timeframe,
        chart_url=alert.chart_url,
    )

    #
    # Priority 4
    #

    if ANALYTICS_ENABLED:
        ANALYTICS_EXECUTOR.submit(
            process_analytics,
            alert=alert,
            screenshot_future=screenshot_future,
            news_future=news_future,
        )

    return {
        "status": "accepted",
        "symbol": alert.symbol,
        "exchange": alert.exchange,
        "timeframe": alert.timeframe,
        "chart_url": alert.chart_url,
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


def process_screenshot(alert):

    try:

        output = build_filename(
            exchange=alert.exchange,
            symbol=alert.symbol,
            timeframe=alert.timeframe,
        )

        screenshot = capture_chart(
            alert.chart_url,
            output,
        )

        send(
            webhook=DISCORD_WEBHOOK,
            image=str(screenshot),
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
) -> None:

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
    try:
        # Priority 4 starts only after the upstream work has settled.
        news_future.result()
        screenshot = screenshot_future.result()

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
