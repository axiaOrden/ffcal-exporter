from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from config import DISCORD_WEBHOOK

from tradingview.chart.capture import capture_chart
from tradingview.chart.utils import build_filename
from tradingview.discord.client import send
from tradingview.news.service import update_news
from tradingview.webhook.parser import parse_alert


NEWS_EXECUTOR = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="news-worker",
)


def process_alert(payload: dict) -> dict:

    alert = parse_alert(payload)

    output = build_filename(
        exchange=alert.exchange,
        symbol=alert.symbol,
        timeframe=alert.timeframe,
    )

    screenshot = capture_chart(
        alert.chart_url,
        output,
    )

    # Priority message:
    # preserve TradingView's original Discord payload
    # and attach the generated chart image.
    send(
        webhook=DISCORD_WEBHOOK,
        payload=payload,
        image=str(screenshot),
    )

    # News processing continues separately.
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
        "screenshot": str(screenshot),
        "news": {
            "status": "processing",
        },
    }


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