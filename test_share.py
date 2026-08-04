from tradingview.chart.capture import wait_for_chart
from tradingview.chart.share import copy_link

from browser import create_driver


CHART_URL = (
    "https://www.tradingview.com/chart/"
    "?symbol=FX%3AUKOIL"
    "&interval=12"
)


def main():

    driver = create_driver(
        headless=True,
    )

    try:

        driver.get(CHART_URL)

        wait_for_chart(driver)

        link = copy_link(driver)

        print()
        print("=" * 80)
        print(link)
        print("=" * 80)

        input("Press Enter to close...")

    finally:

        driver.quit()


if __name__ == "__main__":
    main()