from __future__ import annotations

from .models import NewsItem


def enrich(article: NewsItem, story: dict) -> NewsItem:
    """
    Populate a NewsItem using TradingView Story API metadata.
    """

    article.paywall = story.get("paywall", False)

    article.permission = story.get(
        "permission",
        "",
    )

    article.read_time = story.get(
        "read_time",
        0,
    )

    article.urgency = story.get(
        "urgency",
        0,
    )

    article.copyright = story.get(
        "copyright",
        "",
    )

    article.tags = [
        tag["title"]
        for tag in story.get("tags", [])
    ]

    article.related_symbols = [
        symbol["symbol"]
        for symbol in story.get(
            "related_symbols",
            []
        )
    ]

    article.metadata = story

    return article