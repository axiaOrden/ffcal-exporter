import subprocess
import time

from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.keys import Keys


def copy_image(
    driver,
    timeout=20,
):

    (
        ActionChains(driver)
        .key_down(Keys.CONTROL)
        .key_down(Keys.SHIFT)
        .send_keys("s")
        .key_up(Keys.SHIFT)
        .key_up(Keys.CONTROL)
        .perform()
    )

    start = time.time()

    while time.time() - start < timeout:

        result = subprocess.run(
            [
                "wl-paste",
                "--list-types",
            ],
            capture_output=True,
            text=True,
        )

        if "image/png" in result.stdout:

            image = subprocess.run(
                [
                    "wl-paste",
                    "--type",
                    "image/png",
                ],
                capture_output=True,
            )

            if image.returncode == 0:
                return image.stdout

        time.sleep(0.2)

    return None