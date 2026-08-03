import time

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from pathlib import Path


from pathlib import Path
from shutil import which

CHROMIUM_BINARY = which("chromium") or "/usr/bin/chromium"
CHROMEDRIVER = which("chromedriver") or "/usr/bin/chromedriver"

USER_PROFILE = (
    Path.home()
    / ".config"
    / "ffcal-exporter"
    / "chrome-profile"
)


def create_driver(headless=False):

    options = webdriver.ChromeOptions()
    options.binary_location = CHROMIUM_BINARY

    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")

    options.add_argument(
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/138.0.0.0 Safari/537.36"
    )

    options.add_argument("--disable-blink-features=AutomationControlled")

    options.add_experimental_option(
        "excludeSwitches",
        ["enable-automation"]
    )

    options.add_experimental_option(
        "useAutomationExtension",
        False
    )

    driver = webdriver.Chrome(
        service=Service(CHROMEDRIVER),
        options=options,
    )

    return driver


def open_calendar(driver, url):
    driver.get(url)


def wait_until_loaded(driver, pause=0.75):

    previous = 0

    while True:

        rows = driver.find_elements(
            By.CSS_SELECTOR,
            "tr.calendar__row[data-event-id]"
        )

        current = len(rows)

        print(f"Loaded rows: {current}")

        if current == previous:
            break

        previous = current

        driver.execute_script(
            "arguments[0].scrollIntoView({behavior:'smooth', block:'end'});",
            rows[-1]
        )

        time.sleep(pause)