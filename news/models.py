from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(slots=True)
class NewsItem:

    article_id: str

    symbol: str
    exchange: str

    title: str
    provider: str

    published_at: datetime | None

    url: str

    summary: str = ""
    body: str = ""
    raw_text: str = ""

    author: str = ""
    image_url: str = ""

    tags: list[str] = field(default_factory=list)
    related_symbols: list[str] = field(default_factory=list)

    paywall: bool = False
    permission: str = ""
    read_time: int = 0
    urgency: int = 0
    copyright: str = ""

    locked: bool = False

    metadata: dict = field(default_factory=dict)