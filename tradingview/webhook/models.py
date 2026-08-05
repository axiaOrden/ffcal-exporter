from dataclasses import dataclass


@dataclass(slots=True)
class Alert:

    symbol: str
    exchange: str
    timeframe: str

    direction: str
    signal: str

    candle_time: str

    open: float
    high: float
    low: float
    close: float

    volume: float
    vwap: float

    chart_url: str

    content: str
    embeds: list
