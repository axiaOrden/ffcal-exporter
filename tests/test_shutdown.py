import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from unittest import mock

from tradingview.server import service


class DrainTests(unittest.TestCase):

    def test_queued_work_finishes_before_exit(self):
        executor = ThreadPoolExecutor(max_workers=1)

        done = []
        started = threading.Event()
        gate = threading.Event()

        def job():
            started.set()
            gate.wait(5)
            done.append(True)

        with mock.patch.object(service, "EXECUTORS", ()):
            service.submit(executor, job)

            self.assertTrue(started.wait(2))

            release = threading.Timer(0.05, gate.set)
            release.start()

            try:
                result = service.drain_executors(timeout=5)
            finally:
                release.cancel()
                gate.set()

        self.assertEqual(result["finished"], 1)
        self.assertEqual(result["unfinished"], 0)
        self.assertEqual(done, [True])

    def test_unfinished_work_is_reported_not_dropped(self):
        executor = ThreadPoolExecutor(max_workers=1)

        with mock.patch.object(service, "EXECUTORS", ()):
            service.submit(executor, time.sleep, 0.5)

            result = service.drain_executors(timeout=0.01)

        self.assertEqual(result["finished"], 0)
        self.assertEqual(result["unfinished"], 1)

        executor.shutdown(wait=False, cancel_futures=True)

    def test_drain_is_a_noop_without_work(self):
        with mock.patch.object(service, "EXECUTORS", ()):
            result = service.drain_executors(timeout=1)

        self.assertEqual(result, {"finished": 0, "unfinished": 0})


if __name__ == "__main__":
    unittest.main()
