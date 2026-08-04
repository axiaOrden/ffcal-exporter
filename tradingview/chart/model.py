from dataclasses import dataclass


@dataclass(slots=True)
class ChartSnapshot:

    symbol: str
    exchange: str
    timeframe: str

    share_url: str = ""

    image: bytes | None = None

    file: str = ""
