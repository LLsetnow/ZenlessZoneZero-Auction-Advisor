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
        self.assertFalse(settings['keep_keycard_loot'])
        self.assertEqual(settings['match_reject_rules'], [])
        self.assertEqual(settings['decision_mode'], 'hybrid_rl')
        self.assertEqual(settings['final_bid_strategy'], 'dynamic_rl')
        self.assertEqual(settings['matches'], 0)
        self.assertEqual(settings['max_total_loss'], 4_000_000)

    def test_retired_modes_use_hybrid_without_legacy_config(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.yml'
            save_setting(path, 'valuation_ratio', float('nan'))
            save_setting(path, 'valuation_source', 'screen')
            save_setting(path, 'deepseek_enabled', True)
            self.assertEqual(config_for(path.parent)['decision_mode'], 'hybrid_rl')
            for mode in ('local', 'deepseek', 'lie_flat'):
                save_setting(path, 'decision_mode', mode)
                settings = config_for(path.parent)
                self.assertEqual(settings['decision_mode'], 'lie_flat' if mode == 'lie_flat' else 'hybrid_rl')
                for key in ('valuation_ratio', 'valuation_source', 'deepseek_enabled'):
                    self.assertNotIn(key, settings)

    def test_match_rules_round_trip_and_validate_thresholds(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'settings.yml'
            rules = [{'character': '叶瞬光', 'minimum': 4}, {'character': '卡芙卡', 'minimum': 1}]
            save_setting(path, 'match_reject_rules', rules)
            self.assertEqual(config_for(path.parent)['match_reject_rules'], rules)
        for minimum in (0, 5, True, 1.5):
            with self.subTest(minimum=minimum), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / 'settings.yml'
                save_setting(path, 'match_reject_rules', [{'character': '卡芙卡', 'minimum': minimum}])
                with self.assertRaises(ValueError):
                    config_for(Path(directory))


if __name__ == '__main__':
    unittest.main()
