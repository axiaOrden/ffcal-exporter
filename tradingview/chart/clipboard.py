import hashlib
import subprocess
import time
from pathlib import Path

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys

from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC


def trigger_copy(driver):

    (
        ActionChains(driver)
        .key_down(Keys.CONTROL)
        .key_down(Keys.SHIFT)
        .send_keys("s")
        .key_up(Keys.SHIFT)
        .key_up(Keys.CONTROL)
        .perform()
    )


def _read_png():

    result = subprocess.run(
        [
            "wl-paste",
            "--type",
            "image/png",
        ],
        capture_output=True,
    )

    if result.returncode != 0:
        return None

    return result.stdout or None


def copy_image(
    driver,
    timeout=20,
):

    previous = _read_png()

    previous_hash = (
        hashlib.sha256(previous).digest()
        if previous
        else None
    )

    trigger_copy(driver)

    # Wait until TradingView reports success
    
    snackbar = driver.find_element(
        By.ID,
        "snackbar-container",
    )

    print("=" * 80)
    print(snackbar.get_attribute("innerHTML"))
    print("=" * 80)

    deadline = time.monotonic() + timeout

    while time.monotonic() < deadline:

        current = _read_png()

        if current:

            current_hash = hashlib.sha256(
                current
            ).digest()

            if current_hash != previous_hash:
                return current

        time.sleep(0.2)

    return None


def save_image(
    data,
    filename,
):

    path = Path(filename)

    path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    path.write_bytes(data)

    return path