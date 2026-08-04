import time

import pyperclip

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys


def copy_link(
    driver,
    timeout=20,
):

    previous = pyperclip.paste()

    (
        ActionChains(driver)
        .key_down(Keys.ALT)
        .send_keys("s")
        .key_up(Keys.ALT)
        .perform()
    )

    start = time.time()

    while time.time() - start < timeout:

        current = pyperclip.paste()

        if (
            current != previous
            and current.startswith(
                "https://www.tradingview.com/x/"
            )
        ):
            return current

        time.sleep(0.2)

    return None