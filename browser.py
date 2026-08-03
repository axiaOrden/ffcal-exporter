import time
from shutil import which

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By


CHROMEDRIVER = which("chromedriver") or "/usr/bin/chromedriver"
CHROMIUM_BINARY = which("chromium") or "/usr/bin/chromium"

REMOTE_DEBUG_HOST = "127.0.0.1"
REMOTE_DEBUG_PORT = 9222



def create_worker_window(driver):

    driver.switch_to.new_window("window")

    return driver.current_window_handle


def create_driver(
    attach=True,
    headless=False,
):

    options = webdriver.ChromeOptions()

    #
    # Attach to an already running TradingView Browser
    #
    if attach:

        options.add_experimental_option(
            "debuggerAddress",
            f"{REMOTE_DEBUG_HOST}:{REMOTE_DEBUG_PORT}",
        )

        return webdriver.Chrome(
            service=Service(CHROMEDRIVER),
            options=options,
        )

    #
    # Launch a new Chromium instance
    #
    options.binary_location = CHROMIUM_BINARY

    if headless:
        options.add_argument("--headless=new")
        options.add_argument("--window-size=1920,1080")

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

    options.add_argument(
        "--user-agent=Mozilla/5.0 (X11; Linux x86_64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/138.0.0.0 Safari/537.36"
    )

    service = Service(
        CHROMEDRIVER,
        log_output="chromedriver.log",
    )

    return webdriver.Chrome(
        service=service,
        options=options,
    )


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

        driver.execute_script(
            "arguments[0].scrollIntoView({behavior:'smooth', block:'end'});",
            rows[-1],
        )

        time.sleep(pause)