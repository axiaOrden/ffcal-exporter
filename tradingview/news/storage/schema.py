import os
from pathlib import Path

# NEWS_DATABASE_PATH lets tests and maintenance jobs run against a
# copy. Unset, the service keeps using the existing project file.
DATABASE = Path(
    os.getenv("NEWS_DATABASE_PATH")
    or (Path(__file__).parent / "feeds.sqlite")
)


SCHEMA = """
CREATE TABLE IF NOT EXISTS news (

    article_id      TEXT PRIMARY KEY,

    symbol          TEXT NOT NULL,
    exchange        TEXT NOT NULL,

    provider        TEXT NOT NULL,
    title           TEXT NOT NULL,

    url             TEXT NOT NULL,

    published_at    TEXT,

    summary         TEXT,
    body            TEXT,

    author          TEXT,
    image_url       TEXT,

    tags            TEXT,

    raw_text        TEXT,

    paywall         INTEGER DEFAULT 0,
    locked          INTEGER DEFAULT 0,

    created_at      TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_news_symbol
ON news(symbol);

CREATE INDEX IF NOT EXISTS idx_news_exchange
ON news(exchange);

CREATE INDEX IF NOT EXISTS idx_news_published
ON news(published_at DESC);
"""
