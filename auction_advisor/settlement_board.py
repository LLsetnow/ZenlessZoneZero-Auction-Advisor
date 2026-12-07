from __future__ import annotations

from collections import Counter
from typing import Any

import cv2
import numpy as np
from cv2.typing import MatLike

from .board import COLS, ROWS

# 结算页右侧缩略盘面，与局内左侧的行列编号一致。
BOX_RECT = (887, 321, 1505, 836)
CELL_SIZE = 51.5
QUALITY_HUE = {'Z': (0, 12), 'S': (13, 47), 'C': (48, 89), 'B': (90, 119), 'A': (120, 162)}


def crop_box(frame: MatLike) -> MatLike:
    x1, y1, x2, y2 = BOX_RECT
    return frame[y1:y2, x1:x2]


def cell_edge(index: int) -> int:
    return int(index * CELL_SIZE)


def has_divider(dark: MatLike, row: int, col: int, across: bool) -> bool:
    x1, x2 = cell_edge(col), cell_edge(col + 1)
    y1, y2 = cell_edge(row), cell_edge(row + 1)
    if across:
        band = dark[y1 + 5:y2 - 5, x2 - 2:x2 + 3]
    else:
        band = dark[y2 - 2:y2 + 3, x1 + 5:x2 - 5].T
    return bool(band.mean(axis=0).max() >= 0.84)


def read_quality(tile: MatLike) -> str | None:
    # 插画会覆盖中心，用品质底色更容易露出的四周投票。
    border = np.concatenate((tile[3:9, 5:-5].reshape(-1, 3), tile[-9:-3, 5:-5].reshape(-1, 3),
                             tile[5:-5, 3:9].reshape(-1, 3), tile[5:-5, -9:-3].reshape(-1, 3)))
    hues = border[(border[:, 1] >= 55) & (border[:, 2] >= 53), 0]
    if len(hues) < len(border) * 0.25:
        return None
    votes = {quality: int(((hues >= lo) & (hues <= hi)).sum()) for quality, (lo, hi) in QUALITY_HUE.items()}
    votes['Z'] += int((hues >= 170).sum())
    quality = max(votes, key=votes.__getitem__)
    return quality if votes[quality] >= len(hues) * 0.58 else None


def read_settlement_board(box: MatLike) -> dict[str, Any]:
    hsv = cv2.cvtColor(box, cv2.COLOR_RGB2HSV)
    value = hsv[:, :, 2]
    dark = value < 72
    filled = set()
    for row in range(ROWS):
        for col in range(COLS):
            cell = value[cell_edge(row) + 6:cell_edge(row + 1) - 6, cell_edge(col) + 6:cell_edge(col + 1) - 6]
            if (cell >= 53).mean() >= 0.45:
                filled.add((row, col))

    pending = filled.copy()
    items = []
    uncertain = []
    while pending:
        start = min(pending)
        pending.remove(start)
        group = {start}
        stack = [start]
        while stack:
            row, col = stack.pop()
            for r, c in ((row - 1, col), (row + 1, col), (row, col - 1), (row, col + 1)):
                if (r, c) in pending and not has_divider(dark, min(r, row), min(c, col), r == row):
                    group.add((r, c))
                    pending.remove((r, c))
                    stack.append((r, c))

        top, bottom = min(r for r, _ in group), max(r for r, _ in group)
        left, right = min(c for _, c in group), max(c for _, c in group)
        width, height = right - left + 1, bottom - top + 1
        if (len(group) != width * height
                or any(has_divider(dark, r, c, True) for r, c in group if c < right)
                or any(has_divider(dark, r, c, False) for r, c in group if r < bottom)):
            uncertain.extend([r + 1, c + 1] for r, c in sorted(group))
            continue
        x1, x2, y1, y2 = cell_edge(left), cell_edge(right + 1), cell_edge(top), cell_edge(bottom + 1)
        items.append({'row': top + 1, 'col': left + 1, 'width': width, 'height': height, 'cells': width * height,
                      'quality': read_quality(hsv[y1:y2, x1:x2]), 'category': None,
                      'name': None, 'value': None, 'image_rect': [x1, y1, x2, y2]})

    return {'rows': ROWS, 'columns': COLS, 'occupied_cells': len(filled), 'item_count': len(items),
            'item_count_by_quality': dict(Counter(item['quality'] or 'unknown' for item in items)),
            'uncertain_cells': uncertain, 'items': items}
