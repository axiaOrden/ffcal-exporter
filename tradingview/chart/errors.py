from __future__ import annotations

from dataclasses import dataclass

from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
)


INVALID_SYMBOL = "invalid_symbol"
CHART_TIMEOUT = "chart_timeout"
BROWSER_FAILURE = "browser_failure"
AUTHENTICATION_FAILURE = "authentication_failure"
NETWORK_FAILURE = "network_failure"
CHART_VERIFICATION_FAILURE = "chart_verification_failure"
UNKNOWN_FAILURE = "unknown"


# Only these categories are worth another attempt. A deterministic
# failure (bad symbol, dead browser session, lost authentication)
# fails immediately and, where relevant, stops the whole batch.
_RETRYABLE = {
    CHART_TIMEOUT,
    NETWORK_FAILURE,
    CHART_VERIFICATION_FAILURE,
    UNKNOWN_FAILURE,
}

# Session-level failures make every remaining chart fail too.
_FATAL = {
    BROWSER_FAILURE,
}


@dataclass(frozen=True, slots=True)
class FailureInfo:
    category: str
    retryable: bool
    fatal: bool
    detail: str


class ChartCaptureError(RuntimeError):
    """Base error for capture failures that we classify ourselves."""

    category = UNKNOWN_FAILURE

    def __init__(self, message: str):
        super().__init__(message)
        self.detail = message


class InvalidSymbolError(ChartCaptureError):
    category = INVALID_SYMBOL


class ChartTimeoutError(ChartCaptureError):
    category = CHART_TIMEOUT


class BrowserFailureError(ChartCaptureError):
    category = BROWSER_FAILURE


class AuthenticationError(ChartCaptureError):
    category = AUTHENTICATION_FAILURE


class NetworkError(ChartCaptureError):
    category = NETWORK_FAILURE


class ChartVerificationError(ChartCaptureError):
    category = CHART_VERIFICATION_FAILURE


_BROWSER_FAILURE_MARKERS = (
    "invalid session id",
    "chrome not reachable",
    "disconnected",
    "not connected to devtools",
    "no such window",
    "target window already closed",
    "target frame detached",
    "page crash",
    "cannot connect to chrome",
    "chrome failed to start",
    "failed to start chrome",
    "session not created",
    "unable to discover open pages",
    "browser has closed",
    "no such driver",
)

_NETWORK_FAILURE_MARKERS = (
    "net::err",
    "err_name_not_resolved",
    "err_internet_disconnected",
    "err_connection",
    "err_network_changed",
    "err_timed_out",
    "err_empty_response",
    "name or service not known",
    "temporary failure in name resolution",
)


def classify_failure(error: BaseException) -> FailureInfo:
    """Map an exception onto a capture failure category."""

    detail = f"{type(error).__name__}: {error}"

    if isinstance(error, ChartCaptureError):
        category = error.category

    else:
        message = str(error).lower()

        if isinstance(error, TimeoutException):
            category = CHART_TIMEOUT

        elif any(
            marker in message
            for marker in _NETWORK_FAILURE_MARKERS
        ):
            category = NETWORK_FAILURE

        elif any(
            marker in message
            for marker in _BROWSER_FAILURE_MARKERS
        ):
            category = BROWSER_FAILURE

        elif isinstance(error, WebDriverException):
            # An unclassified WebDriver error usually means the
            # session is unusable; retrying cannot repair it.
            category = BROWSER_FAILURE

        else:
            category = UNKNOWN_FAILURE

    return FailureInfo(
        category=category,
        retryable=category in _RETRYABLE,
        fatal=category in _FATAL,
        detail=detail,
    )
