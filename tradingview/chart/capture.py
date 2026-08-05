from __future__ import annotations

import time
from pathlib import Path

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from browser import create_driver


def open_chart(
    driver,
    chart_url: str,
    *,
    width: int = 1920,
    height: int = 1080,
):

    driver.set_window_size(
        width,
        height,
    )

    driver.set_page_load_timeout(60)

    print(f"Opening: {chart_url}")

    driver.get(chart_url)




def wait_for_chart(
    driver,
    timeout: int = 60,
    settle_time: float = 6,
) -> None:

    wait = WebDriverWait(
        driver,
        timeout,
        poll_frequency=0.5,
    )

    # Page document loaded.
    wait.until(
        lambda d: d.execute_script(
            "return document.readyState"
        ) == "complete"
    )

    # Main chart canvases have real dimensions.
    wait.until(
        lambda d: any(
            canvas.size["width"] > 500
            and canvas.size["height"] > 300
            for canvas in d.find_elements(
                By.TAG_NAME,
                "canvas",
            )
        )
    )

    # Screenshot button means the chart application
    # itself has initialized.
    wait.until(
        lambda d: (
            element := d.find_element(
                By.ID,
                "header-toolbar-screenshot",
            )
        ).is_displayed()
    )

    # Wait until TradingView no longer shows common
    # chart-loading messages.
    wait.until(
        lambda d: not any(
            text in d.find_element(
                By.TAG_NAME,
                "body",
            ).text.lower()
            for text in (
                "loading",
                "connecting",
                "reconnecting",
                "waiting for data",
            )
        )
    )

    # Candles and Pine indicators often render several
    # seconds after the interface becomes available.
    time.sleep(settle_time)


def save_screenshot(
    driver,
    output,
):

    output = Path(output)

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    driver.save_screenshot(
        str(output)
    )

    print(f"Saved: {output}")

    return output


def capture_chart(
    chart_url,
    output,
):

    driver = create_driver(
        attach=False,
        headless=True,
    )

    try:
        driver.set_window_size(
            1920,
            1080,
        )

        driver.set_page_load_timeout(90)

        print(f"Opening: {chart_url}")

        driver.get(chart_url)

        print("Waiting for chart data and indicators...")

        wait_for_chart(
            driver,
            timeout=75,
            settle_time=8,
        )

        print("Chart ready. Capturing image...")

        driver.save_screenshot(
            str(output)
        )

        return output

    except TimeoutException as error:
        driver.save_screenshot(
            "debug_chart_timeout.png"
        )

        raise RuntimeError(
            "TradingView chart failed to render completely."
        ) from error

    finally:
        driver.quit()
