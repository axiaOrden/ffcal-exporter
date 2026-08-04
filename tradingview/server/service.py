from config import DISCORD_WEBHOOK

from tradingview.webhook.parser import parse_alert

from tradingview.chart.capture import capture_chart
from tradingview.chart.utils import build_filename

from tradingview.news.service import update_news
from tradingview.discord.client import send


def process_alert(payload):

    #
    # Parse TradingView webhook
    #

    alert = parse_alert(payload)

    #
    # Screenshot filename
    #

    output = build_filename(
        exchange=alert.exchange,
        symbol=alert.symbol,
        timeframe=alert.timeframe,
    )

    #
    # Capture chart using the ORIGINAL TradingView URL
    #

    screenshot = capture_chart(
        alert.chart_url,
        output,
    )

    #
    # Update local news database
    #

    news = update_news(
        symbol=alert.symbol,
        exchange=alert.exchange,
    )

    #
    # Forward the ORIGINAL TradingView payload
    # with our screenshot attached.
    #

    send(
        webhook=DISCORD_WEBHOOK,
        payload=payload,
        image=str(screenshot),
    )

    #
    # API response
    #

    return {

        "status": "ok",

        "symbol": alert.symbol,
        "exchange": alert.exchange,
        "timeframe": alert.timeframe,

        "chart_url": alert.chart_url,

        "screenshot": str(screenshot),

        "news": news,
    }