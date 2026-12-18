from __future__ import annotations

import time
from pathlib import Path

from selenium.common.exceptions import TimeoutException
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from browser import create_driver

from .errors import (
    AuthenticationError,
    ChartVerificationError,
    InvalidSymbolError,
)


SYMBOL_ERROR_MESSAGES = (
    "this symbol doesn't exist",
    "this symbol is not available",
    "this symbol is unavailable",
    "symbol not found",
    "invalid symbol",
)

HEADER_SYMBOL_SELECTOR = "#header-toolbar-symbol-search"
LEGEND_SYMBOL_SELECTOR = '[data-qa-id="details-element symbol"]'
INTERVAL_SELECTOR = "#header-toolbar-intervals button"

READINESS_SCRIPT = """
const rect = (el) => el ? el.getBoundingClientRect() : null;

const isVisible = (el) => {
    if (!el) return false;
    const box = rect(el);
    if (!box || box.width < 2 || box.height < 2) return false;
    const style = window.getComputedStyle(el);
    return style.visibility !== 'hidden'
        && style.display !== 'none'
        && Number(style.opacity || '1') > 0.01;
};

const textOf = (el) => el ? (el.innerText || el.textContent || '').trim() : '';

const dialogs = Array.from(
    document.querySelectorAll('[role="dialog"], [data-name="login-dialog"]')
).filter(isVisible);

const loginDialog = dialogs.map(textOf).find(
    (text) => /(sign in|log in|login|sign up)/i.test(text)
) || null;

const loaders = Array.from(
    document.querySelectorAll(
        '.tv-space-loader--position_overlay, [data-name="loading-indicator"]'
    )
).filter(isVisible);

const header = document.querySelector('%s');
const legend = document.querySelector('%s');
const intervalButtons = Array.from(document.querySelectorAll('%s'));
// Authenticated profiles can show a row of favorite intervals. The
// first favorite is not necessarily the active chart interval.
const interval = intervalButtons.find(
    (el) => el.getAttribute('aria-checked') === 'true'
) || (
    intervalButtons.some((el) => el.getAttribute('role') === 'radio')
        ? null
        : intervalButtons.find((el) => !el.hasAttribute('aria-haspopup'))
);

return {
    title: document.title || '',
    header_symbol: textOf(header),
    legend_symbol: textOf(legend),
    legend_text: textOf(document.querySelector('[data-name="legend-source-item"]')),
    interval_label: interval ? (interval.getAttribute('aria-label') || '') : '',
    interval_value: interval ? textOf(interval) : '',
    login_dialog: loginDialog,
    loading_overlay: loaders.length > 0 ? textOf(loaders[0]) || 'visible' : null,
    body_text: (document.body.innerText || '').slice(0, 2000),
};
""" % (
    HEADER_SYMBOL_SELECTOR,
    LEGEND_SYMBOL_SELECTOR,
    INTERVAL_SELECTOR,
)


def find_symbol_error(driver) -> str | None:
    """Return TradingView's visible invalid-symbol message, if any."""

    try:
        body = driver.find_element(
            By.TAG_NAME,
            "body",
        ).text

    except Exception:
        return None

    normalized = " ".join(
        body.lower().split()
    )

    # "Invalid symbol" is the chart's static status label and
    # appears together with a more specific message.
    if "this symbol doesn't exist" in normalized:
        return "this symbol doesn't exist"

    for message in SYMBOL_ERROR_MESSAGES:
        if message in normalized:
            return message

    return None


def interval_expectations(
    timeframe: str,
) -> tuple[set[str], set[str]]:
    """Return the labels a TradingView interval control may show."""

    value = str(timeframe).strip().upper()

    if value.isdigit():
        minutes = int(value)

        if minutes < 60:
            label = (
                "1 minute"
                if minutes == 1
                else f"{minutes} minutes"
            )
            return {label}, {f"{minutes}m", str(minutes)}

        if minutes % 60 == 0:
            hours = minutes // 60
            label = (
                "1 hour"
                if hours == 1
                else f"{hours} hours"
            )
            return {label}, {f"{hours}h", str(minutes)}

        return set(), {f"{minutes}m", str(minutes)}

    aliases = {
        "D": ("1 day", "D"),
        "1D": ("1 day", "D"),
        "W": ("1 week", "W"),
        "1W": ("1 week", "W"),
        "M": ("1 month", "M"),
        "1M": ("1 month", "M"),
    }

    if value in aliases:
        label, short = aliases[value]
        return {label}, {short}

    return set(), set()


def _symbol_matches(
    displayed: str,
    exchange: str,
    symbol: str,
) -> bool:
    text = " ".join(displayed.split()).upper()

    if not text:
        return False

    ticker = symbol.strip().upper()
    exchange = exchange.strip().upper()

    return text in {
        ticker,
        f"{exchange}:{ticker}",
    }


def read_chart_state(driver) -> dict:
    return driver.execute_script(READINESS_SCRIPT)


# TradingView occasionally shows an onboarding promo card over the
# candles. It is not an error, but it hides price data.
PROMO_BUTTON_TEXTS = ("Got it",)


def dismiss_chart_promos(driver) -> list[str]:
    """Close known TradingView promo cards before capturing."""

    dismissed = []

    for label in PROMO_BUTTON_TEXTS:
        try:
            buttons = driver.find_elements(
                By.XPATH,
                f"//button[normalize-space()='{label}']",
            )

        except Exception:
            continue

        for button in buttons:
            try:
                if not button.is_displayed():
                    continue

                driver.execute_script(
                    "arguments[0].click();",
                    button,
                )

                dismissed.append(label)
                time.sleep(0.4)

            except Exception:
                continue

    return dismissed


def verify_chart_state(
    state: dict,
    *,
    exchange: str,
    symbol: str,
    timeframe: str,
) -> dict:
    """Reject pages that are not the requested, rendered chart."""

    if state.get("login_dialog"):
        raise AuthenticationError(
            "TradingView shows a login dialog: "
            f"{state['login_dialog'][:120]!r}"
        )

    displayed_symbol = (
        state.get("header_symbol")
        or state.get("legend_symbol")
        or ""
    )

    if not _symbol_matches(displayed_symbol, exchange, symbol):
        raise ChartVerificationError(
            "Requested symbol "
            f"{exchange}:{symbol} but the chart shows "
            f"{displayed_symbol or 'no symbol'}."
        )

    expected_labels, expected_values = interval_expectations(
        timeframe
    )

    label = (state.get("interval_label") or "").strip().lower()
    value = (state.get("interval_value") or "").strip().upper()

    interval_ok = (
        label in {
            item.lower()
            for item in expected_labels
        }
        or value in {
            item.upper()
            for item in expected_values
        }
    )

    if expected_labels and not interval_ok:
        raise ChartVerificationError(
            f"Requested interval {timeframe} but the chart shows "
            f"{state.get('interval_label') or value or 'no interval'}."
        )

    if "\u2205" in state.get("legend_text", ""):
        raise ChartVerificationError(
            "TradingView reports no price data for this chart."
        )

    return {
        "verified": True,
        "displayed_symbol": displayed_symbol,
        "displayed_interval": (
            state.get("interval_label")
            or value
            or None
        ),
        "expected_symbol": f"{exchange}:{symbol}",
        "expected_interval": timeframe,
        "login_dialog": False,
    }


def open_chart(
    driver,
    chart_url: str,
    *,
    width: int = 1920,
    height: int = 1080,
):

    driver.set_window_size(
        width,
        height,
    )

    driver.set_page_load_timeout(60)

    print(f"Opening: {chart_url}")

    try:
        driver.get(chart_url)

    except TimeoutException:
        # TradingView keeps streaming connections open, so a page
        # load timeout does not mean the chart failed. Readiness
        # checks below decide whether the chart actually rendered.
        print(
            "Page load timed out; waiting for the chart anyway."
        )


def wait_for_chart(
    driver,
    timeout: int = 60,
    settle_time: float = 6,
    *,
    exchange: str | None = None,
    symbol: str | None = None,
    timeframe: str | None = None,
    timings: dict | None = None,
) -> dict:
    """Wait for a rendered chart and verify what it displays.

    When ``timings`` is given it is filled with the measured phases:
    ``readiness_wait_seconds`` (UI polling and verification),
    ``settle_seconds`` (candle drawing pause) and
    ``promo_dismissal_seconds``.
    """

    started = time.monotonic()

    wait = WebDriverWait(
        driver,
        timeout,
        poll_frequency=0.5,
    )

    # Page document loaded.
    wait.until(
        lambda d: d.execute_script(
            "return document.readyState"
        ) == "complete"
    )

    # Main chart canvases have real dimensions.
    wait.until(
        lambda d: any(
            canvas.size["width"] > 500
            and canvas.size["height"] > 300
            for canvas in d.find_elements(
                By.TAG_NAME,
                "canvas",
            )
        )
    )

    # Screenshot button means the chart application
    # itself has initialized.
    wait.until(
        lambda d: (
            element := d.find_element(
                By.ID,
                "header-toolbar-screenshot",
            )
        ).is_displayed()
    )

    # An error page also has canvases and the screenshot
    # toolbar, so reject it explicitly instead of capturing
    # a misleading image.
    symbol_error = find_symbol_error(driver)

    if symbol_error:
        raise InvalidSymbolError(
            "TradingView reports an invalid symbol: "
            f"{symbol_error}."
        )

    # A login dialog means the authenticated profile is no
    # longer usable; retrying cannot fix it.
    dialog = read_chart_state(driver)["login_dialog"]

    if dialog:
        raise AuthenticationError(
            "TradingView shows a login dialog: "
            f"{dialog[:120]!r}"
        )

    # Loading overlays regularly cover the chart while the
    # price scale already exists.
    wait.until(
        lambda d: (
            read_chart_state(d)["loading_overlay"] is None
        )
    )

    verification = None

    if exchange and symbol and timeframe:
        verification = verify_chart_state(
            read_chart_state(driver),
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
        )

    if timings is not None:
        timings["readiness_wait_seconds"] = round(
            time.monotonic() - started,
            3,
        )

    # Candles and Pine indicators often render several
    # seconds after the interface becomes available.
    settle_started = time.monotonic()

    time.sleep(settle_time)

    if timings is not None:
        timings["settle_seconds"] = round(
            time.monotonic() - settle_started,
            3,
        )

    promo_started = time.monotonic()

    dismissed = dismiss_chart_promos(driver)

    if dismissed:
        time.sleep(0.4)

    if timings is not None:
        timings["promo_dismissal_seconds"] = round(
            time.monotonic() - promo_started,
            3,
        )

    state = read_chart_state(driver)

    if state.get("login_dialog"):
        raise AuthenticationError(
            "A TradingView login dialog appeared over the chart."
        )

    if state.get("loading_overlay"):
        raise ChartVerificationError(
            "TradingView still shows a loading overlay."
        )

    if verification is not None:
        verification = verify_chart_state(
            state,
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
        )
        verification["dismissed_promos"] = dismissed

    return verification or {"dismissed_promos": dismissed}


def save_screenshot(
    driver,
    output,
):

    output = Path(output)

    output.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    driver.save_screenshot(
        str(output)
    )

    print(f"Saved: {output}")

    return output


def capture_chart(
    chart_url,
    output,
    *,
    headless: bool = True,
    exchange: str | None = None,
    symbol: str | None = None,
    timeframe: str | None = None,
):

    driver = create_driver(
        attach=False,
        headless=headless,
    )

    try:
        open_chart(driver, chart_url)

        print("Waiting for chart data and indicators...")

        wait_for_chart(
            driver,
            timeout=75,
            settle_time=8,
            exchange=exchange,
            symbol=symbol,
            timeframe=timeframe,
        )

        print("Chart ready. Capturing image...")

        save_screenshot(driver, output)

        return output

    finally:
        driver.quit()
