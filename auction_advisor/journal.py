from __future__ import annotations

import json
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import cv2
from cv2.typing import MatLike

from .automation import settlement_revealed
from .reader import normalized_frame
from .settlement_board import BOX_RECT, crop_box, read_settlement_board


class MatchJournal:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.directory: Path | None = None
        self.match_id: str | None = None
        self.index = 0
        self.category_hints: dict[tuple[int, int], set[tuple[str, str | None, int | None, int | None]]] = {}
        self.last_reference: dict[str, Any] | None = None
        self.last_independent: dict[str, Any] | None = None
        self.previous_answer: tuple[dict[str, Any], dict[str, Any]] | None = None
        self.saved_answer_score: tuple[int, int, int, int, int] | None = None

    def observe(self, snapshot: dict[str, Any], frame: MatLike | None, force: bool = False) -> None:
        phase = snapshot['phase']
        # 取消匹配不算完成，但同一次匹配的流程在开局之前也可回放。
        if not force and phase in {'AUCTION_HUB', 'LOBBY', 'UNCERTAIN'} and self.match_id != snapshot['match_id']:
            self.directory = None
            self.match_id = None
            return
        self._directory_for(snapshot['match_id'])
        reference = snapshot.get('ui_reference') or {}
        if type(reference.get('low')) is int and type(reference.get('high')) is int:
            self.last_reference = reference
        if independent := snapshot.get('independent_valuation'):
            self.last_independent = independent
        for item in (snapshot.get('board') or {}).get('items', []):
            if item.get('category') and item.get('kind') in {'outline', 'anchor'}:
                key = (item['row'], item['col'])
                self.category_hints.setdefault(key, set()).add((item['category'], item.get('quality'),
                                                                 item.get('width'), item.get('height')))
        image_name = None
        if frame is not None:
            image_name = f'{self.index:04d}.webp'
            safe = frame.copy()
            safe[-29:, -176:] = 0  # 避免将游戏 UID 保存在回放图片中。
            ok, img = cv2.imencode('.webp', cv2.cvtColor(safe, cv2.COLOR_RGB2BGR), [cv2.IMWRITE_WEBP_QUALITY, 78])
            if ok:
                assert self.directory is not None
                (self.directory / image_name).write_bytes(img.tobytes())
            else:
                image_name = None
        self.write('observation', {'snapshot': snapshot, 'image': image_name})

    def record_box_answer(self, snapshot: dict[str, Any], frame: MatLike | None) -> dict[str, Any] | None:
        # 观察模式也会走这里，并且保存发生在自动点击「下一步」之前。
        if snapshot['phase'] != 'SETTLEMENT' or frame is None:
            self.previous_answer = None
            return None
        self._directory_for(snapshot['match_id'])
        assert self.directory is not None
        frame = normalized_frame(frame)
        box = crop_box(frame)
        board = read_settlement_board(box)
        settlement = snapshot.get('settlement') or {}
        previous_board, previous_settlement = self.previous_answer or ({}, {})
        self.previous_answer = (board, settlement)

        fields = ('box_value', 'winner_total_cost', 'winner_net')
        actual, cost, winner_net = (settlement.get(key) for key in fields)
        amounts_checked = (all(type(settlement.get(key)) is int and settlement[key] == previous_settlement.get(key)
                               for key in fields)
                           and actual - cost == winner_net)
        amounts_complete = amounts_checked and settlement == previous_settlement and settlement_revealed(settlement)
        board_stable = bool(board['items'] and board == previous_board)
        score = (2 if amounts_complete else int(amounts_checked), board['occupied_cells'],
                 -len(board['uncertain_cells']), -board['item_count_by_quality'].get('unknown', 0), int(board_stable))
        if self.saved_answer_score is not None and score <= self.saved_answer_score:
            return None

        items = [self._add_category(item) for item in board['items']]
        board_summary = board | {'items': items, 'stable': board_stable,
                                 'item_count_by_category': dict(Counter(item['category'] or 'unknown' for item in items))}
        answer = {
            'schema_version': 1, 'match_id': snapshot['match_id'],
            'captured_at': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
            'venue': snapshot.get('venue'), 'character': snapshot.get('character'),
            'round': snapshot.get('round'), 'early_final': snapshot.get('early_final'),
            'reference_estimate': self.last_reference,
            'independent_estimate': self.last_independent, 'valuation_source': snapshot.get('valuation_source'),
            'settlement_status': 'verified' if amounts_complete else 'partial' if amounts_checked else 'pending',
            'settlement': {
                'box_value': actual if amounts_checked else None,
                'winner_total_cost': cost if amounts_checked else None,
                'winner_net': winner_net if amounts_checked else None,
                'personal_net': settlement.get('personal_net') if amounts_complete else None,
                'won': settlement.get('won') if amounts_complete else None,
                'other_net_by_seat': settlement.get('other_net_by_seat', {}) if amounts_complete else {},
            },
            'images': {'settlement': 'settlement.webp', 'box': 'box.png', 'box_rect': BOX_RECT},
            'board': board_summary,
        }
        safe = frame.copy()
        safe[-29:, -176:] = 0
        self._write_answer_image('settlement.webp', safe, [cv2.IMWRITE_WEBP_QUALITY, 90])
        self._write_answer_image('box.png', box, [])
        target = self.directory / 'box-answer.json'
        tmp = target.with_suffix('.json.tmp')
        tmp.write_text(json.dumps(answer, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        tmp.replace(target)
        first = self.saved_answer_score is None
        previous_status = self.saved_answer_score[0] if self.saved_answer_score else 0
        self.saved_answer_score = score
        self.write('box_answer_saved', {'file': target.name, 'settlement_status': answer['settlement_status'],
                                        'box_value': answer['settlement']['box_value'], 'item_count': len(items)})
        return answer if first or score[0] > previous_status else None

    def _add_category(self, item: dict[str, Any]) -> dict[str, Any]:
        hints = self.category_hints.get((item['row'], item['col']), set())
        categories = {category for category, quality, width, height in hints
                      if (quality is None or item['quality'] == quality)
                      and (width is None or item['width'] == width)
                      and (height is None or item['height'] == height)}
        if len(categories) == 1:
            return item | {'category': next(iter(categories)), 'category_source': 'in_game_clues'}
        return item | {'category_source': None}

    def _write_answer_image(self, name: str, rgb: MatLike, options: list[int]) -> None:
        assert self.directory is not None
        target = self.directory / name
        ok, data = cv2.imencode(target.suffix, cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), options)
        if not ok:
            raise OSError(f'无法编码 {name}')
        tmp = target.with_suffix(target.suffix + '.tmp')
        tmp.write_bytes(data.tobytes())
        tmp.replace(target)

    def _directory_for(self, match_id: str) -> None:
        if self.match_id == match_id:
            return
        self.match_id = match_id
        timestamp = datetime.now(timezone.utc).strftime('%Y%m%d-%H%M%S')
        self.directory = self.root / f'{timestamp}-{match_id}'
        self.directory.mkdir(parents=True, exist_ok=True)
        self.index = 0
        self.category_hints.clear()
        self.last_reference = None
        self.last_independent = None
        self.previous_answer = None
        self.saved_answer_score = None

    def write(self, event: str, data: dict[str, Any]) -> None:
        if self.directory is None:
            return
        line = {'index': self.index, 'time': datetime.now(timezone.utc).isoformat(timespec='milliseconds'),
                'event': event, **data}
        with (self.directory / 'events.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps(line, ensure_ascii=False, separators=(',', ':')) + '\n')
        self.index += 1
