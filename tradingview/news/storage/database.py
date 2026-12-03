import json
import sqlite3

from .schema import DATABASE
from .schema import SCHEMA


def connect():

    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row

    conn.executescript(SCHEMA)

    return conn


def list_symbols() -> list[tuple[str, str]]:
    """Return every distinct normalized exchange/symbol pair."""

    conn = connect()

    try:
        rows = conn.execute(
            """
            SELECT DISTINCT
                UPPER(TRIM(exchange)) AS exchange,
                UPPER(TRIM(symbol)) AS symbol
            FROM news
            WHERE TRIM(exchange) <> ''
              AND TRIM(symbol) <> ''
            ORDER BY exchange, symbol
            """
        ).fetchall()

        return [
            (row["exchange"], row["symbol"])
            for row in rows
        ]

    finally:
        conn.close()


def exists(
    conn,
    article_id,
):

    row = conn.execute(
        """
        SELECT 1
        FROM news
        WHERE article_id = ?
        """,
        (article_id,),
    ).fetchone()

    return row is not None


def insert(
    conn,
    item,
):

    conn.execute(
        """
        INSERT INTO news
        (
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
            image_url,

            tags,

            raw_text,

            paywall,
            locked

        )
        VALUES
        (
            ?, ?, ?,
            ?, ?,
            ?,
            ?,
            ?, ?,
            ?, ?,
            ?,
            ?,
            ?, ?
        )
        """,
        (
            item.article_id,

            item.symbol,
            item.exchange,

            item.provider,
            item.title,

            item.url,

            item.published_at.isoformat()
            if item.published_at
            else None,

            item.summary,
            item.body,

            item.author,
            item.image_url,

            json.dumps(item.tags),

            item.raw_text,

            int(item.paywall),
            int(item.locked),
        ),
    )

    conn.commit()