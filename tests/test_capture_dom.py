"""Run with RUN_BROWSER_TESTS=1 to check selectors in real Chromium."""

import os
import unittest
from urllib.parse import quote

from browser import create_driver
from tradingview.chart.capture import read_chart_state


@unittest.skipUnless(os.getenv("RUN_BROWSER_TESTS") == "1", "requires Chromium")
class IntervalDOMTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.driver = create_driver(headless=True)

    @classmethod
    def tearDownClass(cls):
        cls.driver.quit()

    def read_interval(self, buttons):
        self.driver.get("data:text/html," + quote(
            '<div id="header-toolbar-intervals">' + buttons + '</div>'
        ))
        return read_chart_state(self.driver)

    def test_selected_favorite_is_used_instead_of_first_favorite(self):
        state = self.read_interval(
            '<button role="radio" aria-checked="false" aria-label="30 seconds">30s</button>'
            '<button role="radio" aria-checked="true" aria-label="5 minutes">5m</button>'
            '<button aria-haspopup="menu" aria-label="Chart interval"></button>'
        )
        self.assertEqual(state["interval_label"], "5 minutes")
        self.assertEqual(state["interval_value"], "5m")

    def test_single_interval_control_without_favorites(self):
        state = self.read_interval(
            '<button aria-label="1 hour">1h</button>'
            '<button aria-haspopup="menu" aria-label="Chart interval"></button>'
        )
        self.assertEqual(state["interval_label"], "1 hour")
        self.assertEqual(state["interval_value"], "1h")
