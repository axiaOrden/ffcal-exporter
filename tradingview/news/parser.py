from __future__ import annotations

from datetime import datetime

from selenium.webdriver.common.by import By

from .models import NewsItem


def parse_news(
    driver,
    symbol: str,
    exchange: str,
    limit: int = 30,
) -> list[NewsItem]:

    cards = driver.find_elements(
        By.CSS_SELECTOR,
        '[data-qa-id="news-headline-card"]'
    )

    print(f"Found {len(cards)} news cards.")

    articles: list[NewsItem] = []

    seen: set[str] = set()

    for card in cards:

        try:

            anchor = card.find_element(
                By.XPATH,
                "./ancestor::a[1]"
            )

            url = anchor.get_attribute("href")

            if not url or url in seen:
                continue

            seen.add(url)

            article_id = (
                url.split("/news/")[1]
                .split("/")[0]
            )

            relative = card.find_element(
                By.CSS_SELECTOR,
                "relative-time"
            )

            published = relative.get_attribute(
                "event-time"
            )

            published_at = None

            if published:

                published_at = datetime.strptime(
                    published,
                    "%a, %d %b %Y %H:%M:%S GMT"
                )

            lines = [
                line.strip()
                for line in card.text.splitlines()
                if line.strip()
            ]

            provider = ""
            title = ""

            if len(lines) >= 2:
                provider = lines[0]
                title = lines[1]

            elif len(lines) == 1:
                title = lines[0]

            articles.append(
                NewsItem(
                    article_id=article_id,
                    symbol=symbol,
                    exchange=exchange,
                    title=title,
                    provider=provider,
                    published_at=published_at,
                    url=url,
                    summary="",
                    body="",
                )
            )

            if len(articles) >= limit:
                break

        except Exception as exc:

            print(exc)

    return articles

