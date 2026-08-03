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


def run(args):

    driver = create_driver(
        attach=args.attach,
        headless=args.headless,
    )

    if args.attach:
        worker_window = create_worker_window(driver)

    try:

        url = build_news_url(
            args.symbol,
            args.exchange,
        )

        print(f"Opening: {url}")

        if args.attach:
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
            args.symbol,
            args.exchange,
            limit=args.limit,
        )

        print(f"\nParsed {len(news)} news items.\n")

        for item in news:

            published = (
                item.published_at.isoformat()
                if item.published_at
                else "Unknown"
            )

            print(f"[{published}] {item.provider}")
            print(item.title)
            print(item.url)
            print("-" * 80)

            article = read_article(
                driver,
                item,
            )

            print(article)

    except TimeoutException:

        print(
            "TradingView news cards did not load "
            "within 30 seconds."
        )

        print(driver.current_url)
        print(driver.title)

        driver.save_screenshot(
            "debug_tradingview.png"
        )

    finally:

        driver.quit()
