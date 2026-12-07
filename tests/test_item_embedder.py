from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

from auction_advisor.board import read_board
from auction_advisor.item_artwork import ItemArtworkIndex
from auction_advisor.item_embedder import load_item_embedder, preprocess_crop_tensor


class ItemEmbedderTests(unittest.TestCase):
    def test_load_bundled_embedder_covers_all_qualities_and_z(self) -> None:
        embedder = load_item_embedder()
        self.assertIsNotNone(embedder)
        assert embedder is not None
        self.assertGreaterEqual(len(embedder.prices), 300)
        self.assertGreaterEqual(int((embedder.grades == 'Z').sum()), 40)

    def test_missing_model_dir_degrades_gracefully(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(load_item_embedder(Path(tmp)))
            index = ItemArtworkIndex(Path(tmp), ml_dir=Path(tmp))
            self.assertIsNone(index.embedder)

    def test_preprocess_crop_tensor_preserves_shape_and_range(self) -> None:
        rect_crop = np.full((130, 64, 3), 180, dtype=np.uint8)
        tensor = preprocess_crop_tensor([rect_crop], size=64)
        self.assertEqual(tensor.shape, (1, 3, 64, 64))
        self.assertEqual(tensor.dtype, np.float32)
        self.assertGreaterEqual(float(tensor.min()), 0.0)
        self.assertLessEqual(float(tensor.max()), 1.0)

    def test_cold_start_artwork_index_identifies_live_z_item_without_templates(self) -> None:
        sample_match = Path(r'F:\ZZZ\ZenlessZoneZero-OneDragon\plugin_data\auction_advisor\matches')
        candidates = sorted(sample_match.glob('20261207-071716*')) if sample_match.is_dir() else []
        if not candidates:
            self.skipTest('Local sample match not available')
        match_dir = candidates[0]
        frames = sorted(match_dir.glob('*.webp'))
        if not frames:
            self.skipTest('No frames in sample match')
        # Pick the last frame before settlement that has the revealed 1x2 Z item at (7, 7)
        tpl = Path('auction_advisor/assets/glyphs')
        with tempfile.TemporaryDirectory() as tmp:
            index = ItemArtworkIndex(Path(tmp))
            self.assertEqual(len(index.templates), 0)
            self.assertIsNotNone(index.embedder)
            found_z = False
            for frame_path in reversed(frames):
                rgb = cv2.cvtColor(cv2.imread(str(frame_path)), cv2.COLOR_BGR2RGB)
                from auction_advisor.reader import normalized_frame
                board = read_board(normalized_frame(rgb), tpl)
                index.identify(rgb, board)
                for it in board['items']:
                    if it.get('quality') == 'Z' and it.get('detail_prices'):
                        self.assertEqual(it['category'], '战术装备')
                        self.assertEqual(it['detail_prices'], [200000])
                        found_z = True
                        break
                if found_z:
                    break
            self.assertTrue(found_z, 'Expected cold-start ONNX embedder to identify Z item')


if __name__ == '__main__':
    unittest.main()
