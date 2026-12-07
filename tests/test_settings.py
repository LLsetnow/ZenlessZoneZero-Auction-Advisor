from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from auction_advisor.settings import config_for, save_setting


class SettingsTests(unittest.TestCase):
    def test_empty_dir_uses_configured_production_defaults(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            settings = config_for(Path(directory))
        self.assertTrue(settings['automatic'])
        self.assertEqual(settings['character'], 'auto')
        self.assertEqual(settings['venue'], '富豪场')
        self.assertFalse(settings['keep_diamond_loot'])
        self.assertEqual(settings['decision_mode'], 'hybrid_rl')
        self.assertFalse(settings['deepseek_enabled'])
        self.assertEqual(settings['valuation_source'], 'hybrid')
        self.assertEqual(settings['valuation_ratio'], 65.0)
        self.assertEqual(settings['final_bid_strategy'], 'dynamic_rl')
        self.assertEqual(settings['matches'], 0)
        self.assertEqual(settings['max_total_loss'], 4_000_000)

    def test_valuation_ratio_clamps_values_above_100_to_100(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.yml'
            save_setting(path, 'valuation_ratio', 250.5)
            settings = config_for(Path(directory))
        self.assertEqual(settings['valuation_ratio'], 100.0)
        self.assertNotIn('strategy', settings)

    def test_valuation_ratio_must_be_finite_and_nonnegative(self) -> None:
        for ratio in (-1, float('inf'), float('nan')):
            with self.subTest(ratio=ratio), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'settings.yml'
                save_setting(path, 'valuation_ratio', ratio)
                with self.assertRaises(ValueError):
                    config_for(Path(directory))


if __name__ == '__main__':
    unittest.main()
