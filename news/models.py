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
    body: str = ""          # Clean article text
    raw_text: str = ""      # Raw page text (optional)
    locked: bool = False
    metadata: dict = field(default_factory=dict)

    author: str = ""
    tags: list[str] = field(default_factory=list)
    image_url: str = ""

    metadata: dict = field(default_factory=dict)