import threading
import time
import unittest
import json
from pathlib import Path
import requests
from concurrent.futures import Future
from types import SimpleNamespace
from unittest import mock

from tradingview.server import service


NEWS_RESULT = {
    "status": "ok",
    "total": 0,
    "saved": 0,
    "skipped": 0,
    "failed": 0,
}


def run_news(*, after):
    service.process_news(
        symbol="GOLD",
        exchange="TVC",
        timeframe="5",
        chart_url="https://example.invalid/chart",
        received_at=time.monotonic(),
        after=after,
    )


class NewsOrderingTests(unittest.TestCase):

    def test_news_starts_only_after_the_screenshot_batch(self):
        calls = []
        screenshot = Future()

        with mock.patch.object(
            service,
            "update_news",
            side_effect=lambda **kwargs: (
                calls.append("news") or NEWS_RESULT
            ),
        ), mock.patch.object(service, "send_news_result"):
            worker = threading.Thread(
                target=run_news,
                kwargs={"after": screenshot},
            )
            worker.start()

            time.sleep(0.3)

            self.assertEqual(calls, [])

            screenshot.set_result(None)
            worker.join(5)

        self.assertFalse(worker.is_alive())
        self.assertEqual(calls, ["news"])

    def test_failed_capture_does_not_block_news(self):
        calls = []
        screenshot = Future()
        screenshot.set_exception(RuntimeError("capture failed"))

        with mock.patch.object(
            service,
            "update_news",
            side_effect=lambda **kwargs: (
                calls.append("news") or NEWS_RESULT
            ),
        ), mock.patch.object(service, "send_news_result"):
            run_news(after=screenshot)

        self.assertEqual(calls, ["news"])


class AlertSubmissionTests(unittest.TestCase):

    def test_discord_failure_still_queues_sample_webhook(self):
        from flask import Flask
        from tradingview.server.routes import register_routes

        app = Flask(__name__)
        register_routes(app)
        payload = json.loads(
            (Path(__file__).resolve().parents[1] / "sample_alert.json").read_text()
        )
        for error in (
            RuntimeError("DISCORD_WEBHOOK is not configured."),
            requests.HTTPError("Discord rejected the alert"),
            requests.Timeout("Discord timed out"),
        ):
            with self.subTest(error=type(error).__name__), mock.patch.object(
                service, "send", side_effect=error
            ), mock.patch.object(
                service, "submit", return_value=Future()
            ) as submit, mock.patch.object(service, "ANALYTICS_ENABLED", False):
                response = app.test_client().post(
                    "/webhook/tradingview", json=payload
                )
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json["discord_alert"]["status"], "failed")
                self.assertEqual(submit.call_count, 2)
                self.assertIs(submit.call_args_list[0].args[1], service.process_screenshot)
                self.assertEqual(submit.call_args_list[0].args[2].symbol, "GOLD")

    def test_alert_submits_screenshot_before_news(self):
        submitted = []
        screenshot_future = Future()

        alert = SimpleNamespace(
            symbol="GOLD",
            exchange="TVC",
            timeframe="5",
            chart_url="https://example.invalid/chart",
        )

        def fake_submit(executor, function, *args, **kwargs):
            submitted.append((function, args, kwargs))
            return screenshot_future

        with mock.patch.object(
            service, "parse_alert", return_value=alert
        ), mock.patch.object(
            service, "send"
        ), mock.patch.object(
            service, "submit", side_effect=fake_submit
        ), mock.patch.object(
            service, "ANALYTICS_ENABLED", False
        ):
            result = service.process_alert({})

        self.assertEqual(result["status"], "accepted")
        self.assertIs(submitted[0][0], service.process_screenshot)
        self.assertIs(submitted[1][0], service.process_news)
        self.assertIs(
            submitted[1][2]["after"],
            screenshot_future,
        )


if __name__ == "__main__":
    unittest.main()
