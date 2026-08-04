import time
from pathlib import Path
from shutil import which

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By


CHROMEDRIVER = which("chromedriver") or "/usr/bin/chromedriver"
CHROMIUM_BINARY = which("chromium") or "/usr/bin/chromium"

REMOTE_DEBUG_HOST = "127.0.0.1"
REMOTE_DEBUG_PORT = 9222

SCRAPER_PROFILE = (
    Path.home()
    / ".config"
    / "forexfactory-scraper"
    / "chromium-profile"
)


def create_driver(
    attach: bool = False,
    headless: bool = False,
):
    options = webdriver.ChromeOptions()

    if attach:
        print("Browser mode: attached")

        options.add_experimental_option(
            "debuggerAddress",
            f"{REMOTE_DEBUG_HOST}:{REMOTE_DEBUG_PORT}",
        )

        return webdriver.Chrome(
            service=Service(CHROMEDRIVER),
            options=options,
        )

    print(
        "Browser mode:",
        "standalone headless"
        if headless
        else "standalone visible",
    )

    SCRAPER_PROFILE.mkdir(
        parents=True,
        exist_ok=True,
    )

    options.binary_location = CHROMIUM_BINARY

    options.add_argument(
        f"--user-data-dir={SCRAPER_PROFILE}"
    )
    options.add_argument(
        "--profile-directory=Default"
    )

    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")
    else:
        options.add_argument("--start-maximized")

    options.add_argument(
        "--disable-blink-features=AutomationControlled"
    )

    options.add_experimental_option(
        "excludeSwitches",
        ["enable-automation"],
    )

    options.add_experimental_option(
        "useAutomationExtension",
        False,
    )

    return webdriver.Chrome(
        service=Service(CHROMEDRIVER),
        options=options,
    )


def create_worker_window(driver):
    driver.switch_to.new_window("window")
    return driver.current_window_handle


def open_calendar(driver, url):
    driver.get(url)


def wait_until_loaded(driver, pause=0.75):
    previous = 0

    while True:
        rows = driver.find_elements(
            By.CSS_SELECTOR,
            "tr.calendar__row[data-event-id]",
        )

        current = len(rows)

        print(f"Loaded rows: {current}")

        if current == previous:
            break

        previous = current

        if not rows:
            break

        driver.execute_script(
            """
            arguments[0].scrollIntoView({
                behavior: 'smooth',
                block: 'end'
            });
            """,
            rows[-1],
        )

        time.sleep(pause)