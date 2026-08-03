import time

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By


CHROMIUM_BINARY = "/usr/bin/chromium"
CHROMEDRIVER = "/usr/bin/chromedriver"

USER_PROFILE = "/home/heaxia/.config/forexfactory-browser"


def create_driver():

    options = webdriver.ChromeOptions()

    options.binary_location = CHROMIUM_BINARY

    options.add_argument(f"--user-data-dir={USER_PROFILE}")
    options.add_argument("--profile-directory=Default")

    options.add_argument("--start-maximized")

    # Reduce obvious Selenium fingerprints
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

    # Remove navigator.webdriver
    driver.execute_script("""
        Object.defineProperty(
            navigator,
            'webdriver',
            {
                get: () => undefined
            }
        );
    """)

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