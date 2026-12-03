import unittest

from selenium.common.exceptions import (
    TimeoutException,
    WebDriverException,
)

from tradingview.chart.errors import (
    AUTHENTICATION_FAILURE,
    BROWSER_FAILURE,
    CHART_TIMEOUT,
    INVALID_SYMBOL,
    NETWORK_FAILURE,
    UNKNOWN_FAILURE,
    AuthenticationError,
    BrowserFailureError,
    ChartTimeoutError,
    ChartVerificationError,
    InvalidSymbolError,
    NetworkError,
    classify_failure,
)


class FailureClassificationTests(unittest.TestCase):

    def test_invalid_symbol_is_deterministic(self):
        info = classify_failure(
            InvalidSymbolError("this symbol doesn't exist")
        )

        self.assertEqual(info.category, INVALID_SYMBOL)
        self.assertFalse(info.retryable)
        self.assertFalse(info.fatal)

    def test_chart_timeout_is_retryable(self):
        info = classify_failure(
            TimeoutException("chart did not become ready")
        )

        self.assertEqual(info.category, CHART_TIMEOUT)
        self.assertTrue(info.retryable)
        self.assertFalse(info.fatal)

    def test_typed_timeout_is_retryable(self):
        info = classify_failure(
            ChartTimeoutError("timed out")
        )

        self.assertEqual(info.category, CHART_TIMEOUT)
        self.assertTrue(info.retryable)

    def test_dead_browser_session_is_fatal(self):
        info = classify_failure(
            WebDriverException("invalid session id")
        )

        self.assertEqual(info.category, BROWSER_FAILURE)
        self.assertFalse(info.retryable)
        self.assertTrue(info.fatal)

    def test_typed_browser_failure_is_fatal(self):
        info = classify_failure(
            BrowserFailureError("chrome not reachable")
        )

        self.assertEqual(info.category, BROWSER_FAILURE)
        self.assertTrue(info.fatal)

    def test_network_failure_is_retryable(self):
        info = classify_failure(
            WebDriverException(
                "unknown error: net::ERR_INTERNET_DISCONNECTED"
            )
        )

        self.assertEqual(info.category, NETWORK_FAILURE)
        self.assertTrue(info.retryable)
        self.assertFalse(info.fatal)

    def test_typed_network_failure_is_retryable(self):
        info = classify_failure(
            NetworkError("connection reset")
        )

        self.assertEqual(info.category, NETWORK_FAILURE)
        self.assertTrue(info.retryable)

    def test_authentication_failure_is_not_retried(self):
        info = classify_failure(
            AuthenticationError("login dialog")
        )

        self.assertEqual(info.category, AUTHENTICATION_FAILURE)
        self.assertFalse(info.retryable)
        self.assertFalse(info.fatal)

    def test_verification_failure_is_retryable(self):
        info = classify_failure(
            ChartVerificationError("wrong symbol")
        )

        self.assertEqual(
            info.category,
            "chart_verification_failure",
        )
        self.assertTrue(info.retryable)

    def test_unexpected_error_stays_retryable_and_isolated(self):
        info = classify_failure(RuntimeError("odd state"))

        self.assertEqual(info.category, UNKNOWN_FAILURE)
        self.assertTrue(info.retryable)
        self.assertFalse(info.fatal)


if __name__ == "__main__":
    unittest.main()
