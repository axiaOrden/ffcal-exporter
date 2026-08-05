from pathlib import Path

from agent.service import analyze_signal
from tradingview.news.storage.database import connect


SYMBOL = "GOLD"
EXCHANGE = "TVC"
LIMIT = 5

SCREENSHOT = (
    Path("tradingview")
    / "chart"
    / "screenshots"
    / "TVC_GOLD_5_20260805_141343.png"
)


ALERT = {
    "symbol": "GOLD",
    "exchange": "TVC",
    "timeframe": "5",
    "direction": "LONG",
    "signal": "BUY",
    "open": 4200.895,
    "high": 4206.735,
    "low": 4199.52,
    "close": 4205.86,
    "volume": 15226,
    "vwap": 4145.411303665,
    "candle_time": "2026-08-05T09:55:00Z",
}


def get_latest_news(
    symbol: str,
    exchange: str,
    limit: int = 5,
) -> list[dict]:

    conn = connect()

    try:
        rows = conn.execute(
            """
            SELECT
                article_id,
                symbol,
                exchange,
                provider,
                title,
                url,
                published_at,
                summary,
                body,
                author,
                tags
            FROM news
            WHERE symbol = ?
              AND exchange = ?
            ORDER BY published_at DESC
            LIMIT ?
            """,
            (
                symbol,
                exchange,
                limit,
            ),
        ).fetchall()

        return [
            {
                "article_id": row["article_id"],
                "provider": row["provider"],
                "title": row["title"],
                "url": row["url"],
                "published_at": row["published_at"],
                "summary": row["summary"],
                "body": row["body"],
                "author": row["author"],
                "tags": row["tags"],
            }
            for row in rows
        ]

    finally:
        conn.close()


def main():

    news = get_latest_news(
        symbol=SYMBOL,
        exchange=EXCHANGE,
        limit=LIMIT,
    )

    print(f"Loaded {len(news)} news articles.")

    if not news:
        print("No matching news found.")
        return

    for index, article in enumerate(
        news,
        start=1,
    ):
        print()
        print(f"{index}. [{article['provider']}]")
        print(article["published_at"])
        print(article["title"])

    screenshot = (
        SCREENSHOT
        if SCREENSHOT.exists()
        else None
    )

    if screenshot:
        print()
        print(f"Using screenshot: {screenshot}")
    else:
        print()
        print("Screenshot not found. Testing text-only mode.")

    response = analyze_signal(
        alert=ALERT,
        news=news,
        screenshot=screenshot,
    )

    print()
    print("=" * 80)
    print("RAW RESPONSE")
    print("=" * 80)
    print(response.raw)

    print()
    print("=" * 80)
    print("PARSED ANALYSIS")
    print("=" * 80)

    for key, value in response.analysis.items():
        print(f"{key}: {value}")


if __name__ == "__main__":
    main()
