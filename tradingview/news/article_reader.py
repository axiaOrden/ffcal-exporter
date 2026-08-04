from pathlib import Path

from .readers.default import read as default_reader
from .readers.moneycontrol import read as moneycontrol_reader
from .readers.tradingeconomics import read as tradingeconomics_reader
from .readers.reuters import read as reuters_reader
from .readers.default import read as default_reader
from .readers.dowjones import read as dowjones_reader


READERS = {
    "Moneycontrol": moneycontrol_reader,
    "Trading Economics": tradingeconomics_reader,
    "Reuters": reuters_reader,
    "Dow Jones Newswires": dowjones_reader,
}


def read_article(driver, article):
    """
    Read one TradingView article.

    Assumes the driver is already using the dedicated
    worker window created by browser.py.
    """

    driver.get(article.url)

    print(driver.current_url)
    print(driver.title)

    debug_page(driver, article)

    reader = READERS.get(
        article.provider,
        default_reader,
    )

    return reader(driver, article)


def debug_page(driver, article):

    debug_dir = Path("debug")
    debug_dir.mkdir(exist_ok=True)

    name = (
        article.provider.lower()
        .replace(" ", "_")
        .replace("/", "_")
    )

    driver.save_screenshot(
        debug_dir / f"{name}.png"
    )

    (debug_dir / f"{name}.html").write_text(
        driver.page_source,
        encoding="utf-8",
    )