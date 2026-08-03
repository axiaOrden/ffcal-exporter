from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

from browser import create_driver
from news.parser import parse_news
from news.tradingview import build_news_url
from news.article_reader import read_article


def main():

    symbol = "GOLD"
    exchange = "TVC"

    driver = create_driver(headless=True)
    print(driver.capabilities["browserName"])
    print(driver.capabilities["browserVersion"])

    try:

        url = build_news_url(
            symbol,
            exchange,
        )

        print(f"Opening: {url}")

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
            limit=30,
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
            news[0],
        )

        print(article);

        

    except TimeoutException:

        print(
            "TradingView news cards did not load "
            "within 30 seconds."
        )

        print(f"Current URL: {driver.current_url}")
        print(f"Page title: {driver.title}")

        with open(
            "debug_tradingview_headless.html",
            "w",
            encoding="utf-8",
        ) as file:

            file.write(driver.page_source)

        driver.save_screenshot(
            "debug_tradingview_headless.png"
        )

        print(
            "Saved debug_tradingview_headless.html "
            "and debug_tradingview_headless.png"
        )

    finally:

        driver.quit()


if __name__ == "__main__":
    main()


# try:
#     open_calendar(driver, source.url)

#     if source.interactive:
#         input(
#             "Scroll until all events are loaded, then press Enter..."
#         )
#     else:
#         wait_until_loaded(driver)

#     events = parse_calendar(driver)
#     events = filter_events(events)

# finally:
#     driver.quit()

# if len(events) < MIN_EVENTS:
#     print(
#         f"Only {len(events)} events found. Export skipped."
#     )
#     return

# output_file = export_ics(events, source.filename)

# print(f"Exported {len(events)} events.")
# print(f"Saved to: {output_file}")
