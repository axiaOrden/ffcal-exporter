from __future__ import annotations

import json
import os

import requests

from agent.config import LMSTUDIO_URL, MODEL, TEMPERATURE, MAX_TOKENS

from .storage.database import connect


SYSTEM_PROMPT = """You are a financial news analyst. Analyze only the supplied news.
Explain the likely effect on the requested asset, distinguish facts from inference,
identify conflicting signals, and do not invent prices or events. This is research,
not personalized financial advice. Return concise Markdown with these headings:
Summary, Bullish factors, Bearish factors, Key risks, and Outlook."""


def get_latest_news(symbol: str, exchange: str, limit: int) -> list[dict]:
    conn = connect()

    try:
        rows = conn.execute(
            """
            SELECT provider, title, url, published_at, summary, body
            FROM news
            WHERE symbol = ? AND exchange = ?
            ORDER BY published_at DESC
            LIMIT ?
            """,
            (symbol.upper(), exchange.upper(), limit),
        ).fetchall()

        return [dict(row) for row in rows]
    finally:
        conn.close()


def analyze_latest_news(
    *, symbol: str, exchange: str, limit: int, model: str | None = None
) -> str:
    news = get_latest_news(symbol, exchange, limit)

    if not news:
        raise RuntimeError(
            f"No stored news found for {exchange.upper()}:{symbol.upper()}."
        )

    payload = {
        "asset": f"{exchange.upper()}:{symbol.upper()}",
        "article_count": len(news),
        "articles": news,
    }
    selected_model = model or os.getenv("LMSTUDIO_MODEL", MODEL)

    response = requests.post(
        LMSTUDIO_URL,
        json={
            "model": selected_model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(payload, ensure_ascii=False),
                },
            ],
            "temperature": TEMPERATURE,
            "max_tokens": MAX_TOKENS,
        },
        timeout=300,
    )
    response.raise_for_status()

    data = response.json()
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError("LM Studio returned an unexpected response.") from exc
