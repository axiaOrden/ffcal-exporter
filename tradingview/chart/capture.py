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
    timeout: int = 45,
):

    WebDriverWait(driver, timeout).until(
        lambda browser:
        browser.execute_script(
            "return document.readyState"
        ) == "complete"
    )

    WebDriverWait(driver, timeout).until(
        lambda browser:
        len(
            browser.find_elements(
                By.TAG_NAME,
                "canvas",
            )
        ) > 0
    )

    # Give TradingView time to finish rendering
    time.sleep(6)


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
    chart_url: str,
    output,
    *,
    width: int = 1920,
    height: int = 1080,
    attach: bool = False,
    headless: bool = True,
):

    driver = create_driver(
        attach=attach,
        headless=headless,
    )

    try:

        open_chart(
            driver,
            chart_url,
            width=width,
            height=height,
        )

        wait_for_chart(driver)

        return save_screenshot(
            driver,
            output,
        )

    except TimeoutException as exc:

        raise RuntimeError(
            "TradingView chart failed to render."
        ) from exc

    finally:

        driver.quit()