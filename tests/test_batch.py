import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

from tradingview.chart import batch
from tradingview.chart.errors import (
    BrowserFailureError,
    ChartTimeoutError,
    InvalidSymbolError,
)
from tradingview.chart.symbols import DEFAULT_SYMBOL_MAP

ALERT_URL = (
    "https://www.tradingview.com/chart/"
    "?symbol=TVC%3AGOLD&interval=5"
)

GOLD_ALERT = SimpleNamespace(
    symbol="GOLD",
    exchange="TVC",
    timeframe="5",
    chart_url=ALERT_URL,
    candle_time="2026-08-05T09:55:00Z",
)

DISCOVERED = [
    ("FX", "UKOIL"),
    ("TVC", "GOLD"),
    ("TVC", "SOLUSD"),
    ("TVC", "UKOIL"),
    ("TVC", "USDIDR"),
]


class FakeDriver:

    def __init__(self):
        self.quit_called = False

    def quit(self):
        self.quit_called = True


def _write_fake_screenshot(driver, output):
    Path(output).write_bytes(b"\x89PNG\r\n\x1a\nfake")
    return Path(output)


class TargetBuildingTests(unittest.TestCase):

    def test_saved_layout_is_used_for_alert_and_related_markets(self):
        with mock.patch.object(batch, "TRADINGVIEW_LAYOUT_ID", "SavedLayout"):
            targets = batch.build_targets(GOLD_ALERT, DISCOVERED)
        self.assertEqual(len(targets), 5)
        for target in targets:
            self.assertTrue(target["chart_url"].startswith(
                "https://www.tradingview.com/chart/SavedLayout/?"
            ))
            self.assertIn("interval=5", target["chart_url"])
        self.assertIn("symbol=TVC%3AGOLD", targets[0]["chart_url"])

    def test_alert_is_first_and_resolution_dedupes_targets(self):
        targets = batch.build_targets(
            GOLD_ALERT,
            DISCOVERED,
            mapping=DEFAULT_SYMBOL_MAP,
        )

        self.assertEqual(targets[0]["source"], "alert")
        self.assertEqual(targets[0]["original_symbol_id"], "TVC:GOLD")
        self.assertEqual(targets[0]["chart_symbol_id"], "TVC:GOLD")
        self.assertEqual(targets[0]["chart_url"], ALERT_URL)

        self.assertEqual(len(targets), 5)

        sol = next(
            target
            for target in targets
            if target["original_symbol_id"] == "TVC:SOLUSD"
        )

        self.assertEqual(sol["chart_symbol_id"], "COINBASE:SOLUSD")
        self.assertEqual(sol["resolution"], "mapped")
        self.assertTrue(sol["remapped"])
        self.assertEqual(sol["filename"], "COINBASE_SOLUSD_5.png")

        idr = next(
            target
            for target in targets
            if target["original_symbol_id"] == "TVC:USDIDR"
        )

        self.assertEqual(idr["chart_symbol_id"], "FX_IDC:USDIDR")

    def test_two_database_pairs_can_share_one_chart(self):
        # The alert itself is resolved when its chart id is invalid,
        # and the original webhook URL is preserved separately.
        sol_targets = batch.build_targets(
            SimpleNamespace(
                symbol="SOLUSD",
                exchange="TVC",
                timeframe="5",
                chart_url="https://example.invalid/chart",
                candle_time="2026-08-05T09:55:00Z",
            ),
            [("COINBASE", "SOLUSD")],
            mapping=DEFAULT_SYMBOL_MAP,
        )

        self.assertEqual(len(sol_targets), 1)

        target = sol_targets[0]

        self.assertEqual(target["chart_symbol_id"], "COINBASE:SOLUSD")
        self.assertEqual(target["resolution"], "mapped")
        self.assertNotEqual(
            target["chart_url"],
            "https://example.invalid/chart",
        )
        self.assertIn("COINBASE%3ASOLUSD", target["chart_url"])

        self.assertEqual(len(target["aliases"]), 1)
        self.assertEqual(
            target["aliases"][0]["source"],
            "news_database",
        )
        self.assertEqual(
            target["aliases"][0]["symbol_id"],
            "COINBASE:SOLUSD",
        )

    def test_alert_symbol_missing_from_database_is_included(self):
        targets = batch.build_targets(
            SimpleNamespace(
                symbol="AAPL",
                exchange="NASDAQ",
                timeframe="15",
                chart_url="https://example.invalid/aapl",
                candle_time="2026-08-05T09:55:00Z",
            ),
            [("FX", "UKOIL")],
            mapping={},
        )

        self.assertEqual(len(targets), 2)
        self.assertEqual(targets[0]["chart_symbol_id"], "NASDAQ:AAPL")
        self.assertEqual(targets[0]["timeframe"], "15")


class ManifestTests(unittest.TestCase):

    def _capture(self, alert, discovered):
        root = Path(
            self.enterContext(tempfile.TemporaryDirectory())
        )

        with ExitStack() as stack:
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "list_symbols",
                    return_value=discovered,
                )
            )
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "create_driver",
                    return_value=FakeDriver(),
                )
            )
            stack.enter_context(
                mock.patch.object(batch, "open_chart")
            )
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "wait_for_chart",
                    return_value={"verified": True},
                )
            )
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "save_screenshot",
                    side_effect=_write_fake_screenshot,
                )
            )
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "build_batch_dir",
                    side_effect=lambda batch_id: (
                        root / batch_id
                    ),
                )
            )

            result = batch.capture_market_batch(alert)

        manifest = json.loads(
            Path(result.manifest_path).read_text()
        )

        return result, manifest

    def test_manifest_records_both_identities(self):
        result, manifest = self._capture(
            GOLD_ALERT,
            DISCOVERED,
        )

        self.assertEqual(manifest["status"], "completed")
        self.assertEqual(manifest["symbols_total"], 5)
        self.assertEqual(manifest["symbols_discovered"], 5)
        self.assertEqual(manifest["screenshot_successes"], 5)
        self.assertEqual(manifest["screenshot_failures"], 0)
        self.assertIsNotNone(manifest["duration_seconds"])

        timings = manifest["timings"]

        self.assertEqual(
            timings["batch_total_seconds"],
            manifest["duration_seconds"],
        )
        self.assertGreaterEqual(
            timings["chart_navigation_seconds"],
            0.0,
        )
        self.assertGreaterEqual(
            timings["chart_readiness_seconds"],
            0.0,
        )
        self.assertGreaterEqual(
            timings["database_read_seconds"],
            0.0,
        )

        first_entry = manifest["symbols"][0]

        self.assertIn("timings", first_entry)
        self.assertGreaterEqual(
            first_entry["timings"]["chart_navigation_seconds"],
            0.0,
        )

        self.assertEqual(
            manifest["original_alert"]["chart_symbol_id"],
            "TVC:GOLD",
        )
        self.assertEqual(
            manifest["original_chart_symbol_id"],
            "TVC:GOLD",
        )
        self.assertEqual(
            manifest["original_chart_url"],
            ALERT_URL,
        )

        first = manifest["symbols"][0]

        self.assertEqual(first["source"], "alert")
        self.assertEqual(first["status"], "success")
        self.assertEqual(first["chart_url"], ALERT_URL)
        self.assertTrue(
            Path(first["screenshot_path"]).is_file()
        )

        sol = next(
            entry
            for entry in manifest["symbols"]
            if entry["original_symbol_id"] == "TVC:SOLUSD"
        )

        self.assertEqual(sol["exchange"], "TVC")
        self.assertEqual(sol["symbol"], "SOLUSD")
        self.assertEqual(sol["chart_exchange"], "COINBASE")
        self.assertEqual(sol["chart_symbol"], "SOLUSD")
        self.assertEqual(
            sol["chart_symbol_id"],
            "COINBASE:SOLUSD",
        )
        self.assertEqual(sol["resolution"], "mapped")
        self.assertTrue(sol["remapped"])
        self.assertEqual(sol["verification"], {"verified": True})

        self.assertEqual(result.manifest["symbols"], manifest["symbols"])
        self.assertIsNotNone(result.original_screenshot)
        self.assertTrue(
            Path(result.original_screenshot).is_file()
        )

    def test_manifest_mapping_is_recorded(self):
        _, manifest = self._capture(
            GOLD_ALERT,
            DISCOVERED,
        )

        self.assertEqual(
            manifest["symbol_mapping"]["resolved"][
                "TVC:USDIDR"
            ],
            "FX_IDC:USDIDR",
        )
        self.assertIsNone(manifest["resolution_error"])

    def test_completed_batch_quits_the_browser_once(self):
        driver = FakeDriver()

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)

            with ExitStack() as stack:
                stack.enter_context(
                    mock.patch.object(
                        batch,
                        "list_symbols",
                        return_value=[("TVC", "GOLD")],
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        batch,
                        "create_driver",
                        return_value=driver,
                    )
                )
                stack.enter_context(
                    mock.patch.object(batch, "open_chart")
                )
                stack.enter_context(
                    mock.patch.object(
                        batch,
                        "wait_for_chart",
                        return_value={},
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        batch,
                        "save_screenshot",
                        side_effect=_write_fake_screenshot,
                    )
                )
                stack.enter_context(
                    mock.patch.object(
                        batch,
                        "build_batch_dir",
                        side_effect=lambda batch_id: (
                            root / batch_id
                        ),
                    )
                )

                batch.capture_market_batch(GOLD_ALERT)

        self.assertTrue(driver.quit_called)


class RetryPolicyTests(unittest.TestCase):

    def _entry(self):
        return batch.build_targets(
            GOLD_ALERT,
            [],
            mapping={},
        )[0]

    def _capture(self, error, *, max_attempts=3):
        entry = self._entry()

        with tempfile.TemporaryDirectory() as directory:
            with mock.patch.object(
                batch,
                "open_chart",
                side_effect=error,
            ), mock.patch.object(
                batch.time,
                "sleep",
            ) as sleep:
                abort = batch._capture_target(
                    FakeDriver(),
                    entry,
                    Path(directory),
                    timeout=1,
                    settle_time=0,
                    max_attempts=max_attempts,
                )

                return entry, abort, sleep

    def test_invalid_symbol_is_not_retried(self):
        entry, abort, sleep = self._capture(
            InvalidSymbolError("this symbol doesn't exist")
        )

        self.assertIsNone(abort)
        self.assertEqual(entry["attempts"], 1)
        self.assertEqual(entry["status"], "failed")
        self.assertEqual(
            entry["failure_category"],
            "invalid_symbol",
        )
        self.assertFalse(entry["retryable"])
        self.assertEqual(len(entry["errors"]), 1)
        sleep.assert_not_called()

    def test_transient_timeout_is_retried(self):
        entry, abort, sleep = self._capture(
            ChartTimeoutError("chart timed out"),
            max_attempts=2,
        )

        self.assertIsNone(abort)
        self.assertEqual(entry["attempts"], 2)
        self.assertEqual(
            entry["failure_category"],
            "chart_timeout",
        )
        self.assertTrue(entry["retryable"])
        sleep.assert_called_once()

    def test_browser_failure_aborts_the_batch(self):
        entry, abort, sleep = self._capture(
            BrowserFailureError("chrome not reachable")
        )

        self.assertIsNotNone(abort)
        self.assertIn("Browser session failed", abort)
        self.assertEqual(entry["attempts"], 1)
        self.assertEqual(
            entry["failure_category"],
            "browser_failure",
        )
        sleep.assert_not_called()


if __name__ == "__main__":
    unittest.main()
