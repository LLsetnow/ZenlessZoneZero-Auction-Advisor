from __future__ import annotations

from pathlib import Path
from typing import Any

import cv2
import numpy as np
from cv2.typing import MatLike

from .board import bounds
from .catalog_valuation import catalog_items
from .item_embedder import OnnxItemEmbedder, load_item_embedder
from .reader import normalized_frame


def artwork(frame: MatLike, item: dict[str, Any]) -> MatLike | None:
    """提取实物彩色图案，排除只有底色和白色品类标记的轮廓。"""
    x1, y1, x2, y2 = bounds(item['row'], item['col'], item['height'], item['width'])
    image = frame[y1 + 11:y2 - 11, x1 + 11:x2 - 11]
    hsv = cv2.cvtColor(image, cv2.COLOR_RGB2HSV)
    background = int(np.median(hsv[:6, :6, 0]))
    difference = np.abs(hsv[:, :, 0].astype(np.int16) - background)
    mask = (np.minimum(difference, 180 - difference) > 8) & (hsv[:, :, 1] > 80) & (hsv[:, :, 2] > 85)
    if mask.mean() < 0.08:
        return None
    return cv2.resize(np.where(mask[:, :, None], image, 0), (32, 32), interpolation=cv2.INTER_AREA)


def compatible(item: dict[str, Any], entry: dict[str, Any]) -> bool:
    return (item['quality'] == entry['quality'] and item.get('category') in (None, entry['category'])
            and sorted((item['width'], item['height'])) == sorted((entry['width'], entry['height'])))


class ItemArtworkIndex:
    def __init__(self, directory: Path, *, ml_dir: Path | None = None) -> None:
        self.directory = directory
        self.entries = {item['id']: item for item in catalog_items()}
        self.templates: dict[int, MatLike] = {}
        self.embedder: OnnxItemEmbedder | None = load_item_embedder(ml_dir)
        for path in directory.glob('*.png'):
            if not path.stem.isdigit() or (item_id := int(path.stem)) not in self.entries:
                continue
            try:
                template = cv2.imdecode(np.frombuffer(path.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
            except OSError:
                continue
            if template is not None and template.shape == (32, 32, 3):
                self.templates[item_id] = template

    def _catalog_id_for(self, item: dict[str, Any], category: str, price: int) -> int | None:
        matches = [
            entry['id'] for entry in self.entries.values()
            if entry['quality'] == item.get('quality')
            and entry['category'] == category
            and entry['value'] == price
            and sorted((entry['width'], entry['height'])) == sorted((item['width'], item['height']))
        ]
        return matches[0] if len(matches) == 1 else None

    def learn(self, frame: MatLike, item: dict[str, Any], detail: dict[str, Any]) -> None:
        if len(detail['prices']) != 1:
            return
        candidates = [entry for entry in self.entries.values()
                      if entry['value'] == detail['prices'][0] and entry['category'] == detail['category']
                      and compatible(item, entry)]
        if len(candidates) != 1 or (item_id := candidates[0]['id']) in self.templates:
            return
        template = artwork(normalized_frame(frame), item)
        if template is None:
            return
        self.templates[item_id] = template
        ok, encoded = cv2.imencode('.png', template)
        if ok:
            try:
                self.directory.mkdir(parents=True, exist_ok=True)
                (self.directory / f'{item_id}.png').write_bytes(encoded.tobytes())
            except OSError:
                return

    def identify(self, frame: MatLike, board: dict[str, Any]) -> None:
        if not self.templates and self.embedder is None:
            return
        normalized = normalized_frame(frame)
        for item in board.get('items', []):
            if item['kind'] != 'outline' or not item.get('quality'):
                continue
            existing = item.get('detail_prices')
            if isinstance(existing, list) and len(existing) == 1:
                continue
            sample = artwork(normalized, item)
            if sample is None:
                continue
            if self.templates:
                candidates = [(item_id, template) for item_id, template in self.templates.items()
                              if compatible(item, self.entries[item_id])]
                if candidates:
                    scores = sorted(((float(cv2.matchTemplate(sample, template, cv2.TM_CCOEFF_NORMED)[0, 0]), item_id)
                                     for item_id, template in candidates), reverse=True)
                    score, item_id = scores[0]
                    if score >= 0.96 and (len(scores) == 1 or score - scores[1][0] >= 0.06):
                        entry = self.entries[item_id]
                        item.update(category=entry['category'], detail_prices=[entry['value']], catalog_id=item_id)
                        continue
            # 仅在未检测到白字品类图标（确认为实物图案）时启用 ONNX 嵌入识别，避免误识未揭示轮廓。
            if self.embedder is not None and item.get('category') is None:
                matched = self.embedder.match_board_item(normalized, item)
                if matched is not None:
                    update: dict[str, Any] = {'category': matched.category, 'detail_prices': [matched.price]}
                    if (catalog_id := self._catalog_id_for(item, matched.category, matched.price)) is not None:
                        update['catalog_id'] = catalog_id
                    item.update(update)
