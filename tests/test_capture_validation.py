import unittest

from tradingview.chart.capture import (
    interval_expectations,
    verify_chart_state,
)
from tradingview.chart.errors import (
    AuthenticationError,
    ChartVerificationError,
)


def state(**overrides):
    base = {
        "header_symbol": "SOLUSD",
        "legend_symbol": "SOLUSD",
        "legend_text": "",
        "interval_label": "5 minutes",
        "interval_value": "5m",
        "login_dialog": None,
        "loading_overlay": None,
    }
    base.update(overrides)
    return base


class IntervalExpectationTests(unittest.TestCase):

    def test_minute_intervals(self):
        self.assertEqual(
            interval_expectations("5"),
            ({"5 minutes"}, {"5m", "5"}),
        )
        self.assertEqual(
            interval_expectations("1"),
            ({"1 minute"}, {"1m", "1"}),
        )

    def test_hour_intervals(self):
        self.assertEqual(
            interval_expectations("60"),
            ({"1 hour"}, {"1h", "60"}),
        )
        self.assertEqual(
            interval_expectations("240"),
            ({"4 hours"}, {"4h", "240"}),
        )

    def test_day_week_month_intervals(self):
        self.assertEqual(
            interval_expectations("D"),
            ({"1 day"}, {"D"}),
        )
        self.assertEqual(
            interval_expectations("W"),
            ({"1 week"}, {"W"}),
        )
        self.assertEqual(
            interval_expectations("M"),
            ({"1 month"}, {"M"}),
        )


class ChartStateVerificationTests(unittest.TestCase):

    def test_rendered_chart_passes(self):
        result = verify_chart_state(
            state(),
            exchange="COINBASE",
            symbol="SOLUSD",
            timeframe="5",
        )

        self.assertTrue(result["verified"])
        self.assertEqual(result["displayed_symbol"], "SOLUSD")
        self.assertEqual(
            result["displayed_interval"],
            "5 minutes",
        )

    def test_exchange_prefixed_symbol_also_passes(self):
        result = verify_chart_state(
            state(header_symbol="COINBASE:SOLUSD"),
            exchange="COINBASE",
            symbol="SOLUSD",
            timeframe="5",
        )

        self.assertTrue(result["verified"])

    def test_wrong_symbol_is_rejected(self):
        with self.assertRaises(ChartVerificationError):
            verify_chart_state(
                state(header_symbol="BTCUSD"),
                exchange="COINBASE",
                symbol="SOLUSD",
                timeframe="5",
            )

    def test_missing_symbol_is_rejected(self):
        with self.assertRaises(ChartVerificationError):
            verify_chart_state(
                state(header_symbol="", legend_symbol=""),
                exchange="COINBASE",
                symbol="SOLUSD",
                timeframe="5",
            )

    def test_wrong_interval_is_rejected(self):
        with self.assertRaises(ChartVerificationError):
            verify_chart_state(
                state(
                    interval_label="1 hour",
                    interval_value="1h",
                ),
                exchange="COINBASE",
                symbol="SOLUSD",
                timeframe="5",
            )

    def test_login_dialog_is_an_auth_failure(self):
        with self.assertRaises(AuthenticationError):
            verify_chart_state(
                state(login_dialog="Sign in to continue"),
                exchange="COINBASE",
                symbol="SOLUSD",
                timeframe="5",
            )


if __name__ == "__main__":
    unittest.main()
