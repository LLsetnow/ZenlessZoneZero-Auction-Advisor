from __future__ import annotations

import re
from typing import Any

import numpy as np
from cv2.typing import MatLike


CARD_OFFSETS = (0, 216, 433)
EN_TEXT = {
    '第 {round} 回合未拍得线索': 'Round {round} · No clue won',
    '第 {round} 回合抢拍阶段未显示获拍线索': 'Round {round} · No won clue shown during early auction',
    '已购买线索': 'Clue purchased',
    '已拍得线索': 'Clue won',
    '第 {slot} 张': 'Card {slot}',
    '原卡位待核对': 'Original card position unknown',
    '线索文字待核对': 'Clue text unknown',
    '价格待核对': 'Price unknown',
    '第 {round} 回合{action}｜{slot}｜{description}｜{price}': 'Round {round} · {action} | {slot} | {description} | {price}',
}


def clue_panel_state(frame: MatLike) -> tuple[list[bool], list[bool]]:
    """读取每个卡位右侧的绿勾和卡面是否留空。"""
    confirmed, empty = [], []
    for offset in CARD_OFFSETS:
        patch = frame[350 + offset:470 + offset, 1686:1810].astype(np.int16)
        red, green, blue = patch.transpose(2, 0, 1)
        mark = (green > 140) & (green - red > 50) & (green - blue > 35)
        rows, columns = np.where(mark)
        confirmed.append(bool(len(rows) >= 1200 and np.ptp(rows) >= 45 and np.ptp(columns) >= 60))
        card = frame[286 + offset:476 + offset, 1171:1631]
        empty.append(bool(float((card.max(axis=2) < 40).mean()) >= 0.985))
    return confirmed, empty


def clue_text_key(text: str) -> str:
    return re.sub(r'[\s、，,。.!！?？]', '', text)


class ClueResultTracker:
    """用同一回合的出卡画面补齐获拍结果中的原卡位和价格。"""

    def __init__(self) -> None:
        self.round_key: tuple[str, int] | None = None
        self.purchase_candidates: dict[int, dict[str, Any]] = {}
        self.auction_slots: dict[str, set[int]] = {}
        self.purchases: set[int] = set()
        self.auction_recorded: bool = False
        self.empty_frames: int = 0
        self.auction_observed: bool = False

    def update(self, snapshot: dict[str, Any]) -> list[dict[str, Any]]:
        if snapshot.get('panel') or snapshot.get('round') is None:
            return []
        phase, round_id = snapshot['phase'], snapshot['round']
        if phase not in {'CLUE_PURCHASE', 'CLUE_AUCTION', 'EARLY_STAGE'}:
            return []
        key = (snapshot['match_id'], round_id)
        if self.round_key != key:
            self.round_key = key
            self.purchase_candidates.clear()
            self.auction_slots.clear()
            self.purchases.clear()
            self.auction_recorded = self.auction_observed = False
            self.empty_frames = 0
        cards = snapshot.get('clue_candidates') or []
        events = []
        if phase == 'CLUE_PURCHASE':
            for card in cards:
                slot = card['slot']
                if card.get('available') and not card.get('confirmed') and card.get('description'):
                    self.purchase_candidates[slot] = card
                if not card.get('confirmed') or slot in self.purchases:
                    continue
                previous = self.purchase_candidates.get(slot, {})
                description = card.get('description') or previous.get('description')
                price = card.get('price')
                if price is None and description and clue_text_key(description) == clue_text_key(previous.get('description', '')):
                    price = previous.get('price')
                self.purchases.add(slot)
                events.append({'kind': 'purchase', 'round': round_id, 'slot': slot,
                               'description': description, 'price': price})
            return events

        result = snapshot.get('clue_auction_result')
        if self.auction_recorded:
            return []
        if phase == 'CLUE_AUCTION' and result is None and len(cards) == 3 and all(c.get('description') for c in cards):
            self.auction_observed = True
            for card in cards:
                self.auction_slots.setdefault(clue_text_key(card['description']), set()).add(card['slot'])
        if result == 'won':
            won = [card for card in cards if card.get('confirmed')]
            if not won or any(not card.get('description') for card in won):
                return []
            for card in won:
                slots = self.auction_slots.get(clue_text_key(card['description']), set())
                events.append({'kind': 'auction_won', 'round': round_id,
                               'slot': next(iter(slots)) if len(slots) == 1 else None,
                               'display_slot': card['slot'], 'description': card['description'],
                               'price': card.get('leading_bid') if card.get('leading_self') else None})
            self.auction_recorded = True
        elif result == 'empty' and (phase == 'EARLY_STAGE' or self.auction_observed):
            self.empty_frames += 1
            if phase == 'EARLY_STAGE' or self.empty_frames >= 2:
                self.auction_recorded = True
                events.append({'kind': 'auction_empty', 'round': round_id, 'phase': phase,
                               'auction_observed': self.auction_observed})
        else:
            self.empty_frames = 0
        return events
