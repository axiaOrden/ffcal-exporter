from pathlib import Path

REAL_PROFILE = Path.home() / ".config/chromium"
SCRAPER_PROFILE = Path.home() / ".cache/forexfactory-profile"


def prepare_profile() -> Path:
    """
    Synchronize the Selenium profile with the user's
    Chromium profile and return the scraper profile path.
    """

    sync_profile()

    return SCRAPER_PROFILE


def sync_profile():
    # We'll implement this later.
    pass