from pathlib import Path

from browser import create_driver
from tradingview.chart.capture import wait_for_chart
from tradingview.chart.clipboard import (
    copy_image,
    save_image,
)


CHART_URL = (
    "https://www.tradingview.com/chart/"
    "?symbol=FX%3AUKOIL"
    "&interval=12"
)

OUTPUT_FILE = (
    Path("debug")
    / "ukoil_12_clipboard.png"
)


def main():

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    driver = create_driver(
        headless=False,
    )

    try:

        print(f"Opening: {CHART_URL}")

        driver.get(CHART_URL)

        wait_for_chart(driver)
        print("Sending Ctrl+Shift+S...")

        image_data = copy_image(
            driver,
            timeout=20,
        )

        if image_data is None:
            print(
                "No PNG image was received "
                "from the clipboard."
            )
            return

        output = save_image(
            image_data,
            OUTPUT_FILE,
        )

        print()
        print("=" * 80)
        print(f"Saved: {output}")
        print(f"Size : {len(image_data):,} bytes")
        print("=" * 80)

        input("Press Enter to close...")

    finally:

        driver.quit()


if __name__ == "__main__":
    main()
