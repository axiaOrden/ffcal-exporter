from urllib.parse import parse_qs, urlparse

from .models import Alert


def parse_chart_url(chart_url: str):

    query = parse_qs(
        urlparse(chart_url).query
    )

    symbol = query["symbol"][0]

    exchange, ticker = symbol.split(":", 1)

    timeframe = query["interval"][0]

    return exchange, ticker, timeframe


def parse_alert(data: dict) -> Alert:

    cg = data["cloudgazer"]

    chart_url = data["embeds"][0]["url"]

    exchange, ticker, timeframe = parse_chart_url(
        chart_url
    )

    return Alert(

        symbol=ticker,
        exchange=exchange,
        timeframe=timeframe,

        direction=cg["direction"],
        signal=cg["signal"],

        candle_time=cg["candle_time"],

        open=cg["open"],
        high=cg["high"],
        low=cg["low"],
        close=cg["close"],

        volume=cg["volume"],
        vwap=cg["vwap"],

        chart_url=chart_url,

        content=data["content"],
        embeds=data["embeds"],
    )