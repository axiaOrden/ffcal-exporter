import unittest

from tradingview.chart.symbols import (
    DEFAULT_SYMBOL_MAP,
    SYMBOL_MAP_ENV,
    load_symbol_map,
    resolve_chart_symbol,
)


class DefaultMappingTests(unittest.TestCase):

    def test_known_invalid_pairs_are_remapped(self):
        self.assertEqual(
            DEFAULT_SYMBOL_MAP["TVC:SOLUSD"],
            "COINBASE:SOLUSD",
        )
        self.assertEqual(
            DEFAULT_SYMBOL_MAP["TVC:USDIDR"],
            "FX_IDC:USDIDR",
        )

    def test_remapped_symbol_reports_both_identities(self):
        resolved = resolve_chart_symbol(
            "TVC",
            "SOLUSD",
            mapping=DEFAULT_SYMBOL_MAP,
        )

        self.assertEqual(resolved.original_id, "TVC:SOLUSD")
        self.assertEqual(resolved.chart_id, "COINBASE:SOLUSD")
        self.assertEqual(resolved.resolution, "mapped")
        self.assertTrue(resolved.remapped)

        manifest = resolved.to_manifest()

        self.assertEqual(manifest["original_exchange"], "TVC")
        self.assertEqual(manifest["original_symbol"], "SOLUSD")
        self.assertEqual(manifest["chart_exchange"], "COINBASE")
        self.assertEqual(manifest["chart_symbol"], "SOLUSD")

    def test_valid_pair_passes_through_unchanged(self):
        resolved = resolve_chart_symbol(
            "TVC",
            "GOLD",
            mapping=DEFAULT_SYMBOL_MAP,
        )

        self.assertEqual(resolved.chart_id, "TVC:GOLD")
        self.assertEqual(resolved.resolution, "unchanged")
        self.assertFalse(resolved.remapped)

    def test_identifiers_are_normalized(self):
        resolved = resolve_chart_symbol(
            " tvc ",
            " solusd ",
            mapping=DEFAULT_SYMBOL_MAP,
        )

        self.assertEqual(resolved.original_id, "TVC:SOLUSD")
        self.assertEqual(resolved.chart_id, "COINBASE:SOLUSD")

    def test_empty_identifiers_are_rejected(self):
        with self.assertRaises(ValueError):
            resolve_chart_symbol("", "GOLD", mapping={})

        with self.assertRaises(ValueError):
            resolve_chart_symbol("TVC", "  ", mapping={})


class EnvironmentMappingTests(unittest.TestCase):

    def test_environment_entries_extend_the_defaults(self):
        mapping = load_symbol_map(
            {
                SYMBOL_MAP_ENV: (
                    '{"tvc:xauusd": "fx_idc:xauusd"}'
                )
            }
        )

        self.assertEqual(
            mapping["TVC:XAUUSD"],
            "FX_IDC:XAUUSD",
        )
        # Built-in defaults are still available.
        self.assertEqual(
            mapping["TVC:SOLUSD"],
            "COINBASE:SOLUSD",
        )

    def test_environment_can_override_a_default(self):
        mapping = load_symbol_map(
            {
                SYMBOL_MAP_ENV: (
                    '{"TVC:SOLUSD": "BINANCE:SOLUSDT"}'
                )
            }
        )

        self.assertEqual(
            mapping["TVC:SOLUSD"],
            "BINANCE:SOLUSDT",
        )

    def test_invalid_json_is_reported(self):
        with self.assertRaises(ValueError):
            load_symbol_map({SYMBOL_MAP_ENV: "{not json"})

    def test_mapping_values_must_be_full_symbols(self):
        with self.assertRaises(ValueError):
            load_symbol_map(
                {SYMBOL_MAP_ENV: '{"TVC:SOLUSD": "SOLUSD"}'}
            )

    def test_non_object_json_is_rejected(self):
        with self.assertRaises(ValueError):
            load_symbol_map(
                {SYMBOL_MAP_ENV: '["TVC:SOLUSD"]'}
            )


if __name__ == "__main__":
    unittest.main()
