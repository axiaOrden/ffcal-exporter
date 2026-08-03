from __future__ import annotations

import hashlib
from datetime import datetime, timezone
from urllib.parse import urljoin

from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait

from news.models import NewsItem


BASE_URL = "https://www.tradingview.com"


def build_news_url(symbol: str, exchange: str) -> str:
    return (
        f"{BASE_URL}/symbols/{symbol.upper()}/news/"
        f"?exchange={exchange.upper()}"
    )


def _article_id(url: str, title: str) -> str:
    value = f"{url}|{title}".encode("utf-8")
    return hashlib.sha256(value).hexdigest()[:20]


def _clean_text(value: str | None) -> str:
    return " ".join((value or "").split())


def wait_for_news(driver, timeout: int = 30) -> None:
    WebDriverWait(driver, timeout).until(
        lambda browser: len(
            browser.find_elements(By.CSS_SELECTOR, "a[href*='/news/']")
        ) > 0
    )


def parse_news(
    driver,
    symbol: str,
    exchange: str,
    limit: int = 30,
) -> list[NewsItem]:

    articles: list[NewsItem] = []
    seen: set[str] = set()

    links = driver.find_elements(
        By.CSS_SELECTOR,
        "a[href*='/news/']",
    )

    for link in links:
        href = link.get_attribute("href")
        title = _clean_text(link.text)

        if not href or not title:
            continue

        url = urljoin(BASE_URL, href)

        if url in seen:
            continue

        seen.add(url)

        container = link

        try:
            container = link.find_element(
                By.XPATH,
                "./ancestor::*[self::article or self::div][1]",
            )
        except Exception:
            pass

        text = _clean_text(container.text)

        articles.append(
            NewsItem(
                article_id=_article_id(url, title),
                symbol=symbol.upper(),
                exchange=exchange.upper(),
                title=title,
                source="",
                published_at=None,
                url=url,
                summary=text,
            )
        )

        if len(articles) >= limit:
            break

    return articles