from concurrent.futures import ThreadPoolExecutor

from config import DISCORD_WEBHOOK

from tradingview.chart.capture import capture_chart
from tradingview.chart.utils import build_filename

from tradingview.discord.client import send

from tradingview.news.service import update_news

from tradingview.webhook.parser import parse_alert


SCREENSHOT_EXECUTOR = ThreadPoolExecutor(
    max_workers=2,
    thread_name_prefix="screenshot-worker",
)

NEWS_EXECUTOR = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="news-worker",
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

    SCREENSHOT_EXECUTOR.submit(
        process_screenshot,
        alert,
    )

    #
    # Priority 3
    #

    NEWS_EXECUTOR.submit(
        process_news,
        symbol=alert.symbol,
        exchange=alert.exchange,
        timeframe=alert.timeframe,
        chart_url=alert.chart_url,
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

    except Exception:

        import traceback

        traceback.print_exc()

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

    except Exception as error:
        print(
            f"News update failed for "
            f"{exchange}:{symbol}: {error}"
        )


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