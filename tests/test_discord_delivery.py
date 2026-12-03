import json
import tempfile
import unittest
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import requests

from tradingview.chart import batch
from tradingview.chart.symbols import DEFAULT_SYMBOL_MAP
from tradingview.discord import delivery as discord_delivery
from tradingview.discord.delivery import ScreenshotDelivery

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

SOL_ENTRY = {
    "exchange": "TVC",
    "symbol": "SOLUSD",
    "original_symbol_id": "TVC:SOLUSD",
    "chart_exchange": "COINBASE",
    "chart_symbol": "SOLUSD",
    "chart_symbol_id": "COINBASE:SOLUSD",
    "remapped": True,
    "source": "news_database",
    "timeframe": "5",
    "filename": "COINBASE_SOLUSD_5.png",
    "captured_at": "2026-12-03T10:15:00Z",
}


class FakeDriver:

    def __init__(self):
        self.quit_called = False

    def quit(self):
        self.quit_called = True


def _http_error(status, *, retry_after=None):
    body = {"retry_after": retry_after} if retry_after is not None else {}
    headers = (
        {"Retry-After": str(retry_after)}
        if retry_after is not None
        else {}
    )

    response = SimpleNamespace(
        status_code=status,
        headers=headers,
        json=lambda: body,
    )

    error = requests.HTTPError(f"{status} Client Error")
    error.response = response

    return error


class PayloadTests(unittest.TestCase):

    def test_message_carries_resolved_identity_and_timestamp(self):
        payload = discord_delivery.build_payload(
            SOL_ENTRY,
            filename="COINBASE_SOLUSD_5.png",
        )

        embed = payload["embeds"][0]
        fields = {
            field["name"]: field["value"]
            for field in embed["fields"]
        }

        self.assertEqual(fields["Exchange"], "`COINBASE`")
        self.assertEqual(fields["Symbol"], "`SOLUSD`")
        self.assertEqual(fields["Timeframe"], "`5`")
        self.assertEqual(fields["Captured"], "`2026-12-03T10:15:00Z`")
        self.assertEqual(fields["Source"], "news database")
        self.assertIn("`TVC:SOLUSD`", fields["Resolved"])
        self.assertIn("`COINBASE:SOLUSD`", fields["Resolved"])

        self.assertIn("COINBASE:SOLUSD", payload["content"])
        self.assertEqual(
            embed["image"]["url"],
            "attachment://COINBASE_SOLUSD_5.png",
        )

    def test_alert_chart_is_labelled_as_the_alert(self):
        payload = discord_delivery.build_payload(
            {
                "chart_exchange": "TVC",
                "chart_symbol": "GOLD",
                "chart_symbol_id": "TVC:GOLD",
                "source": "alert",
                "timeframe": "5",
                "captured_at": "2026-12-03T10:00:00Z",
                "remapped": False,
            },
            filename="TVC_GOLD_5.png",
        )

        embed = payload["embeds"][0]
        fields = {
            field["name"]: field["value"]
            for field in embed["fields"]
        }

        self.assertEqual(fields["Source"], "alert chart")
        self.assertNotIn("Resolved", fields)


class DeliveryTests(unittest.TestCase):

    def setUp(self):
        directory = self.enterContext(
            tempfile.TemporaryDirectory()
        )
        self.path = Path(directory) / "COINBASE_SOLUSD_5.png"
        self.path.write_bytes(b"\x89PNG\r\n\x1a\nfake")
        self.sleeps = []

    def _delivery(self, attempts=3):
        return ScreenshotDelivery(
            "https://discord.invalid/webhook",
            sleep=self.sleeps.append,
            attempts=attempts,
        )

    def test_one_message_per_chart_file(self):
        with mock.patch.object(
            discord_delivery,
            "send",
            return_value={"id": "123"},
        ) as send:
            status = self._delivery()(SOL_ENTRY, self.path)

        self.assertEqual(status["status"], "delivered")
        self.assertEqual(status["message_id"], "123")
        self.assertEqual(len(status["delivered_at"]), 20)

        send.assert_called_once()
        kwargs = send.call_args.kwargs

        self.assertEqual(kwargs["image"], str(self.path))
        self.assertTrue(kwargs["payload"]["embeds"])

    def test_duplicate_chart_is_skipped_without_a_request(self):
        delivery = self._delivery()

        with mock.patch.object(
            discord_delivery,
            "send",
            return_value={"id": "123"},
        ) as send:
            first = delivery(SOL_ENTRY, self.path)
            second = delivery(SOL_ENTRY, self.path)

        self.assertEqual(first["status"], "delivered")
        self.assertEqual(second["status"], "skipped_duplicate")
        self.assertEqual(send.call_count, 1)
        self.assertEqual(delivery.delivered, 1)
        self.assertEqual(delivery.skipped, 1)

    def test_rate_limit_retry_after_is_honoured(self):
        with mock.patch.object(
            discord_delivery,
            "send",
            side_effect=[
                _http_error(429, retry_after=0.2),
                {"id": "456"},
            ],
        ) as send:
            status = self._delivery()(SOL_ENTRY, self.path)

        self.assertEqual(status["status"], "delivered")
        self.assertEqual(status["attempts"], 2)
        self.assertEqual(send.call_count, 2)
        self.assertEqual(self.sleeps, [0.2])

    def test_permanent_error_is_not_retried(self):
        with mock.patch.object(
            discord_delivery,
            "send",
            side_effect=_http_error(400),
        ) as send:
            status = self._delivery()(SOL_ENTRY, self.path)

        self.assertEqual(status["status"], "failed")
        self.assertEqual(status["http_status"], 400)
        self.assertEqual(send.call_count, 1)
        self.assertEqual(self.sleeps, [])

    def test_server_error_is_retried_then_reported(self):
        with mock.patch.object(
            discord_delivery,
            "send",
            side_effect=_http_error(500),
        ) as send:
            status = self._delivery(attempts=2)(
                SOL_ENTRY,
                self.path,
            )

        self.assertEqual(status["status"], "failed")
        self.assertEqual(send.call_count, 2)
        self.assertEqual(len(self.sleeps), 1)

    def test_missing_file_is_reported_as_failed(self):
        with mock.patch.object(
            discord_delivery,
            "send",
        ) as send:
            status = self._delivery()(
                SOL_ENTRY,
                self.path.with_name("absent.png"),
            )

        self.assertEqual(status["status"], "failed")
        send.assert_not_called()


class BatchDeliveryTests(unittest.TestCase):

    def _capture(self, deliver):
        root = Path(
            self.enterContext(tempfile.TemporaryDirectory())
        )

        events = []

        def fake_save(driver, output):
            Path(output).write_bytes(b"\x89PNG\r\n\x1a\nfake")
            events.append(("capture", Path(output).stem))

        def recording_deliver(entry, path):
            events.append(("deliver", entry["chart_symbol_id"]))
            return deliver(entry, path)

        with ExitStack() as stack:
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "list_symbols",
                    return_value=DISCOVERED,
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
                    side_effect=fake_save,
                )
            )
            stack.enter_context(
                mock.patch.object(
                    batch,
                    "build_batch_dir",
                    side_effect=lambda batch_id: root / batch_id,
                )
            )

            result = batch.capture_market_batch(
                GOLD_ALERT,
                deliver=recording_deliver,
            )

        manifest = json.loads(
            Path(result.manifest_path).read_text()
        )

        return result, manifest, events

    def test_each_chart_is_delivered_before_the_next_capture(self):
        sent = []

        def deliver(entry, path):
            sent.append(entry["chart_symbol_id"])
            return {"status": "delivered", "attempts": 1}

        _, manifest, events = self._capture(deliver)

        # capture, deliver, capture, deliver, ...
        self.assertEqual(
            [kind for kind, _ in events],
            ["capture", "deliver"] * 5,
        )

        self.assertEqual(sent[0], "TVC:GOLD")
        self.assertEqual(
            len(sent),
            len(set(sent)),
            "the same chart must not be delivered twice",
        )

        self.assertEqual(manifest["screenshot_successes"], 5)
        self.assertEqual(manifest["discord_delivered"], 5)
        self.assertEqual(manifest["discord_failed"], 0)

        for entry in manifest["symbols"]:
            self.assertEqual(entry["status"], "success")
            self.assertEqual(entry["discord"]["status"], "delivered")

    def test_failed_uploads_do_not_stop_capture(self):
        delivery = ScreenshotDelivery(
            "https://discord.invalid/webhook",
            sleep=self.sleeps_never,
            attempts=1,
        )

        with mock.patch.object(
            discord_delivery,
            "send",
            side_effect=_http_error(400),
        ) as send:
            result, manifest, _ = self._capture(delivery)

        self.assertEqual(send.call_count, 5)
        self.assertEqual(manifest["screenshot_successes"], 5)
        self.assertEqual(manifest["screenshot_failures"], 0)
        self.assertEqual(manifest["status"], "completed")
        self.assertEqual(manifest["discord_delivered"], 0)
        self.assertEqual(manifest["discord_failed"], 5)

        for entry in manifest["symbols"]:
            self.assertEqual(entry["status"], "success")
            self.assertEqual(entry["discord"]["status"], "failed")
            self.assertTrue(
                Path(entry["screenshot_path"]).is_file()
            )

        self.assertTrue(Path(result.manifest_path).is_file())

    def sleeps_never(self, seconds):
        raise AssertionError(
            f"upload should not have slept {seconds}s"
        )

    def test_capture_without_delivery_still_records_status(self):
        result, manifest, _ = self._capture(lambda entry, path: {
            "status": "not_attempted",
            "attempts": 0,
        })

        self.assertEqual(manifest["screenshot_successes"], 5)
        self.assertEqual(manifest["discord_not_attempted"], 5)
        self.assertTrue(
            Path(result.manifest_path).is_file()
        )


if __name__ == "__main__":
    unittest.main()
