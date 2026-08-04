from __future__ import annotations

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from browser import (
    create_driver,
    create_worker_window,
)

from .article_reader import read_article
from .parser import parse_news
from .tradingview import build_news_url

from .storage.database import (
    connect,
    exists,
    insert,
)


def update_news(
    *,
    symbol: str,
    exchange: str,
    limit: int = 30,
    attach: bool = False,
    headless: bool = True,
) -> dict:

    symbol = symbol.upper()
    exchange = exchange.upper()

    conn = connect()

    driver = create_driver(
        attach=attach,
        headless=headless,
    )

    worker_window = None

    if attach:
        worker_window = create_worker_window(driver)

    saved = 0
    skipped = 0
    failed = 0
    total = 0

    try:
        url = build_news_url(
            symbol,
            exchange,
        )

        print(f"Opening: {url}")

        if worker_window:
            driver.switch_to.window(worker_window)

        driver.get(url)

        WebDriverWait(driver, 30).until(
            EC.presence_of_element_located(
                (
                    By.CSS_SELECTOR,
                    '[data-qa-id="news-headline-card"]',
                )
            )
        )

        news = parse_news(
            driver,
            symbol,
            exchange,
            limit=limit,
        )

        total = len(news)

        print(f"\nParsed {total} news items.\n")

        for item in news:
            published = (
                item.published_at.isoformat()
                if item.published_at
                else "Unknown"
            )

            print(f"[{published}] {item.provider}")
            print(item.title)
            print(item.url)

            if exists(conn, item.article_id):
                skipped += 1

                print("Already exists. Skipping.")
                print("-" * 80)
                continue

            print("-" * 80)

            try:
                article = read_article(
                    driver,
                    item,
                )

                insert(
                    conn,
                    article,
                )

                saved += 1

                print(f"Saved: {article.article_id}")
                print()

            except Exception as exc:
                failed += 1

                print(
                    f"Failed to store {item.article_id}: "
                    f"{exc}"
                )
                print()

        print("=" * 80)
        print(f"Total   : {total}")
        print(f"Saved   : {saved}")
        print(f"Skipped : {skipped}")
        print(f"Failed  : {failed}")

        return {
            "status": "ok",
            "symbol": symbol,
            "exchange": exchange,
            "total": total,
            "saved": saved,
            "skipped": skipped,
            "failed": failed,
        }

    except TimeoutException as exc:
        debug_file = "debug_tradingview.png"

        driver.save_screenshot(
            debug_file
        )

        raise RuntimeError(
            "TradingView news cards did not load "
            "within 30 seconds. "
            f"Debug screenshot saved to {debug_file}."
        ) from exc

    finally:
        conn.close()

        # Be careful: when attached, quit() may close the
        # attached Selenium session and potentially affect
        # the worker window.
        driver.quit()
