import threading
import time
import weakref
from pathlib import Path
from shutil import which

from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from config import CHROMIUM_USER_DATA_DIR, CHROMIUM_PROFILE_DIRECTORY

try:
    import fcntl
except ImportError:  # pragma: no cover - the deployment target is Linux
    fcntl = None


CHROMEDRIVER = which("chromedriver") or "/usr/bin/chromedriver"
CHROMIUM_BINARY = which("chromium") or "/usr/bin/chromium"

REMOTE_DEBUG_HOST = "127.0.0.1"
REMOTE_DEBUG_PORT = 9222

SCRAPER_PROFILE = CHROMIUM_USER_DATA_DIR

PROFILE_LOCK_FILE = (
    SCRAPER_PROFILE.parent
    / f".{SCRAPER_PROFILE.name}.lock"
)

_PROFILE_THREAD_LOCK = threading.Lock()

# Guards against a nested launch in the same thread, which would
# deadlock on the non-reentrant lock above.
_HOLDER_LOCK = threading.Lock()
_HOLDER_THREAD_ID: int | None = None


def _acquire_profile_lock():
    """Serialize standalone Chromium launches that share one profile."""

    global _HOLDER_THREAD_ID

    with _HOLDER_LOCK:
        if _HOLDER_THREAD_ID == threading.get_ident():
            raise RuntimeError(
                "A Chromium session already holds the shared profile "
                "in this thread; nested launches would corrupt it."
            )

    _PROFILE_THREAD_LOCK.acquire()

    handle = None

    try:
        PROFILE_LOCK_FILE.parent.mkdir(
            parents=True,
            exist_ok=True,
        )

        handle = open(
            PROFILE_LOCK_FILE,
            "a+",
        )

        if fcntl is not None:
            fcntl.flock(
                handle.fileno(),
                fcntl.LOCK_EX,
            )

        with _HOLDER_LOCK:
            _HOLDER_THREAD_ID = threading.get_ident()

        return handle

    except Exception:
        if handle is not None:
            handle.close()

        _PROFILE_THREAD_LOCK.release()
        raise


class _ProfileLease:
    """Release the shared profile lock exactly once."""

    def __init__(self, handle):
        self._handle = handle
        self._released = False
        self._lock = threading.Lock()

    def release(self):
        global _HOLDER_THREAD_ID

        with self._lock:
            if self._released:
                return

            self._released = True

        try:
            if fcntl is not None:
                fcntl.flock(
                    self._handle.fileno(),
                    fcntl.LOCK_UN,
                )

        finally:
            try:
                self._handle.close()

            finally:
                with _HOLDER_LOCK:
                    _HOLDER_THREAD_ID = None

                _PROFILE_THREAD_LOCK.release()


def _guard_profile_lifecycle(driver, lease):
    """Release the profile lock when the driver exits.

    quit() releases it explicitly. weakref.finalize covers a driver
    that is dropped without quit(), including a crashed session.
    """

    quit_driver = driver.quit

    def quit_and_release():
        try:
            return quit_driver()

        finally:
            lease.release()

    driver.quit = quit_and_release

    weakref.finalize(driver, lease.release)

    return driver


def create_driver(
    attach: bool = False,
    headless: bool = False,
    timings: dict | None = None,
):
    """Create a driver, optionally recording startup timings.

    ``timings`` is filled with ``profile_lock_wait_seconds`` (time
    spent waiting for the shared Chromium profile) and
    ``browser_start_seconds`` (ChromeDriver plus Chromium startup).
    """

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
        f"--profile-directory={CHROMIUM_PROFILE_DIRECTORY}"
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

    lock_started = time.monotonic()

    lock_handle = _acquire_profile_lock()

    if timings is not None:
        timings["profile_lock_wait_seconds"] = round(
            time.monotonic() - lock_started,
            3,
        )

    lease = _ProfileLease(lock_handle)
    driver = None

    start_started = time.monotonic()

    try:
        driver = webdriver.Chrome(
            service=Service(CHROMEDRIVER),
            options=options,
        )

        if timings is not None:
            timings["browser_start_seconds"] = round(
                time.monotonic() - start_started,
                3,
            )

        return _guard_profile_lifecycle(
            driver,
            lease,
        )

    except Exception:
        if driver is not None:
            try:
                driver.quit()
            except Exception:
                pass

        lease.release()
        raise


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
