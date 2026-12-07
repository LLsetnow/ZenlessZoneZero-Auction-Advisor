from __future__ import annotations

import re
from collections import Counter
from decimal import Decimal, ROUND_FLOOR
import json
from typing import Any
from uuid import uuid4

from .catalog_valuation import estimate_from_board
from .hybrid_policy import hybrid_assessment, hybrid_clue_evaluation, hybrid_final_bid_decision
from .item_details import item_key, resolve_item
from .miyabi import category_clue_gain, clue_priority, role_context
from .reader import CATEGORIES, parse_stat
from .yeshunguang import yeshunguang_category_gain, yeshunguang_clue_priority, yeshunguang_context

SPENDING = {'BUY_CLUE', 'BID_CLUE', 'BID_FINAL', 'EARLY_AUCTION'}
LIVE_PHASES = {'CLUE_PURCHASE', 'PUBLIC_CLUE', 'CLUE_AUCTION', 'FINAL_AUCTION'}
CATALOG_BID_BASIS = '图鉴估值（最低～均价）'
CLUE_FLOOR_BASIS = '已知线索下界'
GUIDANCE = {
    'LOBBY': '选好场次和角色后点击匹配。',
    'VENUE_LOCKED': '点确认关闭未解锁提示，再选场次。',
    'CHARACTER_SELECT': '选好目标头像并点确定，回主页核对当前角色。',
    'MATCHING': '等待匹配成功。', 'MATCH_READY': '核对场次，点击准备。',
    'WAITING_FOR_START': '等待全员准备进入第 1 回合。',
    'EARLY_STAGE': '抢拍阶段，等待最终拍卖。',
    'UNCERTAIN': '等待可识别的拍卖大亨画面。',
    'LOOT_SELECTION': '检查带出栏，选择左上角有白色钻石的藏品。',
    'LOOT_CONFIRM': '点击确认收下转化硬币。',
}


def result(snapshot: dict[str, Any], action: str, reason: str, *, slot: int | None = None,
           value: int | None = None, cap: int | None = None, confidence: str = 'medium',
           missing: list[str] | None = None) -> dict[str, Any]:
    estimate = snapshot.get('independent_valuation') or snapshot['local_valuation']
    return {'schema_version': 1, 'request_id': snapshot['request_id'], 'phase': snapshot['phase'],
            'action': action, 'clue_slot': slot, 'amount': value, 'max_amount': cap,
            'valuation': {key: estimate[key] for key in ('low', 'high', 'basis')} if estimate else None,
            'confidence': confidence,
            'reason': reason, 'missing': missing or []}


def valuation(facts: list[dict[str, Any]]) -> dict[str, Any] | None:
    amounts = {(f['scope'], f.get('qualifier'), f['metric']): Decimal(str(f['value'])) - Decimal(str(f.get('error', 0))) for f in facts}
    total = amounts.get(('all', None, 'total_value'))
    if total is not None:
        return {'low': int(total), 'high': int(total), 'basis': '全仓总价值'}
    for count, average, label in (('total_cells', 'avg_per_cell', '总占格 × 全仓格价'),
                                   ('count', 'avg_per_item', '总件数 × 全仓单件均价')):
        n = amounts.get(('all', None, count))
        avg = amounts.get(('all', None, average))
        if n is not None and avg is not None:
            midpoint = n * avg
            # 均价换算保守地覆盖显示取整误差。
            low = max(0, int((midpoint - n * Decimal('0.5')).to_integral_value(rounding=ROUND_FLOOR)))
            high = int(midpoint + n * Decimal('0.5') + 1)
            return {'low': low, 'high': high, 'basis': label}

    subtotals = {}
    for group in ('category', 'rank'):
        groups = {qualifier for scope, qualifier, _ in amounts if scope == group}
        subtotal = Decimal(0)
        expected = set(CATEGORIES) - {'服饰日用'} if group == 'category' else set('ZSABC')
        exact_groups = {qualifier for qualifier in expected if (group, qualifier, 'total_value') in amounts}
        if exact_groups == expected:
            exact = int(sum(amounts[group, qualifier, 'total_value'] for qualifier in expected))
            return {'low': exact, 'high': exact, 'basis': '全部品类总价值相加' if group == 'category' else '全部品质总价值相加'}
        for qualifier in groups:
            value = amounts.get((group, qualifier, 'total_value'))
            if value is None:
                n = amounts.get((group, qualifier, 'count'))
                avg = amounts.get((group, qualifier, 'avg_per_item'))
                if n is not None and avg is not None:
                    value = max(Decimal(0), n * (avg - Decimal('0.5')))
            subtotal += value or 0
        subtotals[group] = int(subtotal)
    best = max(subtotals, key=subtotals.__getitem__)
    return {'low': subtotals[best], 'high': None, 'basis': '已知同维度分组总价下界'} if subtotals[best] else None


def _valuation_cache_key(snapshot: dict[str, Any]) -> str:
    """只提取影响全仓估价的实质输入（盘面、已确认线索、回合与角色状态）。"""
    board = snapshot.get('board') or {}
    payload = {
        'round': snapshot.get('round'),
        'early_final': bool(snapshot.get('early_final')),
        'character': snapshot.get('character') or {},
        'confirmed_clues': snapshot.get('confirmed_clues') or [],
        'local_valuation': snapshot.get('local_valuation'),
        'miyabi': snapshot.get('miyabi'),
        'yeshunguang': snapshot.get('yeshunguang'),
        'board': {
            'rows': board.get('rows'),
            'columns': board.get('columns'),
            'items': board.get('items') or [],
            'visible_cells': board.get('visible_cells') or [],
            'occluded_cells': board.get('occluded_cells') or [],
        },
    }
    return json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


class MatchMemory:
    def __init__(self) -> None:
        self.match_id: str = uuid4().hex
        self.phase: str = 'WAITING'
        self.round: int | None = None
        self.entry_fee: int | None = None
        self.venue: str | None = None
        self.early: bool = False
        self.entry_counted: bool | None = None
        self.character: dict[str, str | None] = {}
        self.facts: dict[str, dict[str, Any]] = {}
        self.conflicts: set[str] = set()
        self.item_details: dict[tuple[int, int, int, int, str], dict[str, Any]] = {}
        self._valuation_key: str | None = None
        self._valuation_cache: dict[str, Any] | None = None
        self._purchase_state: tuple[int | None, int | None, int] | None = None
        self._known_outlines: dict[tuple[int, int, int, int], dict[str, Any]] = {}
        self._known_anchors: dict[tuple[int, int], dict[str, Any]] = {}

    def update(self, observation: dict[str, Any], limits: dict[str, int | None],
               valuation_ratio: float = 50.0, *, decision_mode: str = 'local',
               valuation_source: str = 'mixed', final_bid_strategy: str = 'gradual') -> dict[str, Any]:
        phase = observation['phase']
        panel = observation.get('panel')
        if panel and phase == 'UNCERTAIN' and self.phase in LIVE_PHASES:
            phase = self.phase
        lobby_states = {'LOBBY', 'VENUE_LOCKED', 'CHARACTER_SELECT', 'MATCHING', 'MATCH_READY', 'WAITING_FOR_START'}
        if phase in lobby_states and self.phase not in lobby_states:
            self.match_id = uuid4().hex
            self.round = self.entry_fee = self.entry_counted = self.venue = None
            self.early = False
            self.facts.clear()
            self.conflicts.clear()
            self.item_details.clear()
            self.character = {}
            self._valuation_key = None
            self._valuation_cache = None
            self._purchase_state = None
            self._known_outlines.clear()
            self._known_anchors.clear()
        if phase == 'LOBBY':
            self.entry_fee = observation.get('entry_fee')
            self.venue = observation.get('venue')
            self.character = observation.get('character', {})
        current_round = observation.get('round')
        new_match = self.phase in {'SETTLEMENT', 'LOOT_SELECTION', 'LOOT_CONFIRM'} and phase in LIVE_PHASES
        if new_match or (current_round == 1 and self.round is not None and self.round > 1):
            self.match_id = uuid4().hex
            self.round = None
            self.entry_fee = self.entry_counted = None
            self.early = False
            self.facts.clear()
            self.conflicts.clear()
            self.item_details.clear()
            self._valuation_key = None
            self._valuation_cache = None
            self._purchase_state = None
            self._known_outlines.clear()
            self._known_anchors.clear()
        if current_round is not None:
            self.round = current_round
        if phase in {'EARLY_TRANSITION', 'EARLY_STAGE'} or (phase == 'FINAL_AUCTION' and self.round is not None and self.round < 4):
            self.early = True
        if phase != 'UNCERTAIN':
            self.phase = phase
        for fact in observation.get('new_clues', []):
            key = fact['id']
            prior = self.facts.get(key)
            if key in self.conflicts:
                continue
            prior_error = prior.get('error', 0) if prior else 0
            error = fact.get('error', 0)
            if prior and abs(prior['value'] - fact['value']) > prior_error + error + 1e-8:
                self.facts.pop(key)
                self.conflicts.add(key)
            elif prior is None or error < prior_error:
                self.facts[key] = fact

        spent = observation.get('ui_spent')
        if self.entry_fee and phase == 'CLUE_PURCHASE' and current_round == 1:
            if spent == 0:
                self.entry_counted = False
            elif spent == self.entry_fee and observation.get('uncharged_first_round'):
                self.entry_counted = True
        cost = None
        if spent is not None:
            if self.entry_fee == 0 or self.entry_counted is True:
                cost = spent
            elif self.entry_fee is not None and self.entry_counted is False:
                cost = spent + self.entry_fee

        facts = sorted(self.facts.values(), key=lambda fact: fact['id'])
        snapshot = {key: value for key, value in observation.items() if key not in {'new_clues', 'uncharged_first_round'}}
        if board := observation.get('board'):
            if phase in LIVE_PHASES and panel is None:
                board = self._stabilize_board(board)
            if detail := observation.get('item_detail'):
                item = resolve_item(board, detail, observation.get('item_detail_target'))
                if item is not None:
                    key = item_key(item)
                    previous = self.item_details.get(key)
                    if previous is None or Counter(detail['prices']) <= Counter(previous['prices']):
                        self.item_details[key] = detail
                        if previous != detail:
                            snapshot['resolved_item_detail'] = {'row': item['row'], 'col': item['col'], **detail}
            items = []
            for item in board['items']:
                detail = self.item_details.get(item_key(item)) if item['kind'] == 'outline' else None
                if detail and item['category'] in (None, detail['category']):
                    item = item | {'category': detail['category'], 'detail_prices': detail['prices']}
                    item.pop('catalog_id', None)
                items.append(item)
            snapshot['board'] = board | {'items': items}
        snapshot.update(phase=phase, request_id=uuid4().hex, match_id=self.match_id, round=self.round,
                        confirmed_clues=facts, spent_this_match=cost, limits=dict(limits),
                        venue=self.venue or {0: '大众场', 50000: '新贵场'}.get(self.entry_fee),
                        character=self.character, local_valuation=valuation(facts), allowed_actions=['WAIT'],
                        valuation_ratio=valuation_ratio, early_final=self.early, decision_mode=decision_mode,
                        valuation_source=valuation_source, final_bid_strategy=final_bid_strategy)
        prepare_policy(snapshot)
        if phase in LIVE_PHASES and decision_mode != 'lie_flat' and panel in (None, 'ITEM_DETAILS'):
            val_key = _valuation_cache_key(snapshot)
            if val_key != self._valuation_key:
                self._valuation_cache = estimate_from_board(snapshot)
                self._valuation_key = val_key
            snapshot['independent_valuation'] = dict(self._valuation_cache) if self._valuation_cache is not None else None
            if chosen := bid_valuation(snapshot):
                snapshot['bid_valuation'] = dict(zip(('low', 'high', 'basis'), chosen))
        if phase == 'CLUE_PURCHASE' and not panel:
            rem = snapshot.get('remaining_purchases')
            cards = snapshot.get('clue_candidates') or []
            avail_cnt = sum(1 for c in cards if c.get('available') is True)
            prev = self._purchase_state
            transitioning = (
                prev is not None
                and prev[0] == self.round
                and type(rem) is int and rem > 0 and prev[1] == rem
                and avail_cnt < prev[2]
            )
            self._purchase_state = (self.round, rem, avail_cnt)
        else:
            transitioning = False
            if phase != 'CLUE_PURCHASE':
                self._purchase_state = None
        self._allow(snapshot, purchase_transition=transitioning)
        return snapshot

    def _stabilize_board(self, board: dict[str, Any]) -> dict[str, Any]:
        """单局盘面单调记忆：防止虚线锚点或高阶藏品呼吸光效闪烁导致单帧消失或退化为 uncertain。"""
        raw_items = board.get('items') or []
        for item in raw_items:
            if item.get('kind') == 'outline' and item.get('width') and item.get('height'):
                key = (int(item['row']), int(item['col']), int(item['width']), int(item['height']))
                prev = self._known_outlines.get(key)
                if prev is None:
                    self._known_outlines[key] = dict(item)
                else:
                    merged = dict(prev)
                    for field in ('quality', 'category', 'catalog_id'):
                        if item.get(field) is not None:
                            merged[field] = item[field]
                    if item.get('detail_prices'):
                        old_dp = prev.get('detail_prices')
                        if not old_dp or len(item['detail_prices']) <= len(old_dp):
                            merged['detail_prices'] = list(item['detail_prices'])
                    self._known_outlines[key] = merged

        outline_cells: set[tuple[int, int]] = set()
        for r, c, w, h in self._known_outlines:
            for rr in range(r, r + h):
                for cc in range(c, c + w):
                    outline_cells.add((rr, cc))

        # 已被完整轮廓覆盖的锚点自动升级移除
        for pos in list(self._known_anchors):
            if pos in outline_cells:
                self._known_anchors.pop(pos, None)

        for item in raw_items:
            if item.get('kind') == 'anchor':
                pos = (int(item['row']), int(item['col']))
                if pos in outline_cells:
                    continue
                prev = self._known_anchors.get(pos)
                if prev is None:
                    self._known_anchors[pos] = dict(item)
                else:
                    merged = dict(prev)
                    for field in ('quality', 'category'):
                        if item.get(field) is not None:
                            merged[field] = item[field]
                    self._known_anchors[pos] = merged

        merged_items = [dict(self._known_outlines[k]) for k in sorted(self._known_outlines)]
        merged_items.extend(dict(self._known_anchors[k]) for k in sorted(self._known_anchors))
        for item in raw_items:
            if item.get('kind') == 'uncertain':
                pos = (int(item['row']), int(item['col']))
                if pos not in outline_cells and pos not in self._known_anchors:
                    merged_items.append(dict(item))

        visible = {tuple(cell) for cell in board.get('visible_cells', [])}
        visible |= outline_cells | set(self._known_anchors)
        return board | {'items': merged_items, 'visible_cells': [[r, c] for r, c in sorted(visible)]}

    @staticmethod
    def _allow(snapshot: dict[str, Any], *, purchase_transition: bool = False) -> None:
        phase = snapshot['phase']
        allowed = snapshot['allowed_actions']
        if phase == 'SETTLEMENT':
            allowed.append('REVIEW')
        if phase == 'FINAL_AUCTION' and not snapshot.get('panel'):
            snapshot['final_auction'] = dict(snapshot.get('final_auction', {}), legal_bids=[])
        lie_flat = snapshot.get('decision_mode') == 'lie_flat'
        minimum_seconds = 2 if lie_flat or phase == 'FINAL_AUCTION' else 3
        if phase not in LIVE_PHASES or snapshot.get('panel') or (snapshot.get('seconds_left') or 0) < minimum_seconds:
            return
        if lie_flat:
            allowed.append('CONTINUE' if phase in {'CLUE_PURCHASE', 'PUBLIC_CLUE'} else 'PASS')
            return
        if phase == 'CLUE_PURCHASE':
            remaining = snapshot.get('remaining_purchases')
            if remaining == 0:
                allowed.append('CONTINUE')
            elif purchase_transition:
                return
            else:
                balance = snapshot.get('balance')
                cards = snapshot['clue_candidates']
                # The active per-card button is stronger evidence than quota OCR;
                # never skip the purchase phase solely because the counter was missed.
                if (remaining is not None and remaining < 0) or balance is None:
                    return
                # A partial OCR frame is enough if at least one affordable card is fully readable.
                # Requiring all three cards to be complete can miss the purchase window.
                visible = [card for card in cards if card.get('available') is True
                           and type(card.get('price')) is int and card['price'] >= 0]
                if not visible:
                    return
                if any(can_take_clue(snapshot, card, 'price') for card in visible):
                    allowed.append('BUY_CLUE')
                    return
                # 雅/叶瞬光要看到其他可用候选后才因信息重复跳过购买。
                # 金额或卡面仍在加载时，留一帧补读，避免错过未显示的好卡。
                if ('miyabi' not in snapshot and 'yeshunguang' not in snapshot) or len(visible) == len(cards):
                    allowed.append('CONTINUE')
        elif phase == 'PUBLIC_CLUE':
            allowed.append('CONTINUE')
        else:
            allowed.append('PASS')
        balance = snapshot.get('balance')
        if balance is None:
            return
        early = snapshot.get('early_auction')
        if (early and early.get('available') and phase in LIVE_PHASES - {'FINAL_AUCTION'}
                and not (snapshot.get('miyabi') or {}).get('keep_rounds')
                and not (snapshot.get('yeshunguang') or {}).get('keep_rounds')
                and not (phase == 'CLUE_AUCTION' and best_category_gain(snapshot, 'next_bid') > 0)):
            fee, start = early.get('fee'), early.get('starting_bid')
            assessed_value, spent = reference_target(snapshot), snapshot['spent_this_match']
            if fee is not None and start is not None and assessed_value is not None and spent is not None:
                if fee + start <= usable_cap(snapshot, assessed_value):
                    allowed.append('EARLY_AUCTION')
        if phase == 'CLUE_AUCTION':
            if snapshot.get('leading_clue') is not None:
                return
            if select_auction_clue(snapshot) is not None:
                allowed.append('BID_CLUE')
        if phase == 'FINAL_AUCTION':
            final = snapshot['final_auction']
            if final.get('is_leading') is not False or (final.get('remaining_bids') or 0) <= 0:
                return
            minimum, step = final.get('minimum_bid'), final.get('step')
            cap = final_bid_cap(snapshot)
            if minimum is None or not step or cap is None:
                return
            if snapshot.get('final_bid_strategy') == 'dynamic_rl':
                decision = hybrid_final_bid_decision(
                    snapshot, cap=cap, minimum=minimum, step=step, highest_bid=final.get('highest_bid'),
                )
                final['dynamic_rl_decision'] = decision
                if decision['action'] == 'BID_FINAL' and decision['amount'] is not None and cap >= minimum:
                    maximum = minimum + ((cap - minimum) // step) * step
                    final['legal_bids'] = list(range(minimum, min(maximum, minimum + 49 * step) + 1, step))
                    if decision['amount'] not in final['legal_bids']:
                        final['legal_bids'].append(decision['amount'])
                        final['legal_bids'].sort()
                    allowed.append('BID_FINAL')
                return
            if (snapshot.get('seconds_left') or 0) > 5:
                return
            if cap >= minimum:
                maximum = minimum + ((cap - minimum) // step) * step
                if snapshot.get('final_bid_strategy') == 'one_shot':
                    final['legal_bids'] = list(dict.fromkeys((minimum, maximum)))
                else:
                    final['legal_bids'] = list(range(minimum, min(maximum, minimum + 49 * step) + 1, step))
                allowed.append('BID_FINAL')


def bid_valuation(snapshot: dict[str, Any]) -> tuple[int, int, str] | None:
    """决定本次报价用哪个区间，图鉴估价从最低值到去高价后的均值。"""
    reference = snapshot.get('ui_reference') or {}
    low, high = reference.get('low'), reference.get('high')
    ui = (low, high, '界面参考估值') if type(low) is int and type(high) is int and 0 <= low <= high else None
    mode = snapshot.get('valuation_source', 'mixed')
    if mode == 'screen':
        return ui
    estimate = snapshot.get('independent_valuation')
    if estimate and (mode == 'independent' or estimate['complete']):
        if estimate['source'] == 'catalog':
            return (estimate['low'], estimate.get('average', estimate.get('typical', estimate['high'])),
                    CATALOG_BID_BASIS)
        return estimate['low'], estimate['high'], '独立估值'
    clue = snapshot.get('local_valuation')
    if mode == 'independent' or ui is None:
        if clue and clue['low'] > 0:
            return clue['low'], clue['low'], CLUE_FLOOR_BASIS
        return None
    return ui


def _use_hybrid_final(snapshot: dict[str, Any]) -> bool:
    return snapshot.get('valuation_source') == 'hybrid' or snapshot.get('decision_mode') == 'hybrid_rl'


def reference_target(snapshot: dict[str, Any]) -> int | None:
    if _use_hybrid_final(snapshot):
        if assessed := hybrid_assessment(snapshot):
            return assessed['target_budget']
    valuation_range = bid_valuation(snapshot)
    if valuation_range is None:
        return None
    low, high, _ = valuation_range
    ratio = Decimal(str(snapshot.get('valuation_ratio', 50.0)))
    ratio = min(Decimal(100), max(Decimal(0), ratio))
    return int((Decimal(low) + Decimal(high - low) * ratio / 100).to_integral_value(rounding=ROUND_FLOOR))


def bid_basis_text(snapshot: dict[str, Any]) -> str:
    if _use_hybrid_final(snapshot):
        if assessed := hybrid_assessment(snapshot):
            tag = '精确锁价' if assessed['exact_override'] else '预测箱值'
            beta_tag = f"β={assessed['beta']:.2f}·自适应" if assessed.get('adaptive') else f"β={assessed['beta']:.2f}"
            return (f"混合模型（{assessed['venue']} {beta_tag}）{tag} "
                    f"{assessed['predicted_value']:,}，预算基准 {assessed['target_budget']:,}；")
    selected = bid_valuation(snapshot)
    if selected is None:
        return ''
    low, high, label = selected
    return (f'{label} {low:,}～{high:,}，区间位置 {snapshot["valuation_ratio"]:g}%，'
            f'预算基准 {reference_target(snapshot):,}；')


def usable_cap(snapshot: dict[str, Any], assessed_value: int) -> int:
    limits = snapshot['limits']
    cap = assessed_value - snapshot['spent_this_match'] - limits['min_profit'] - limits['risk_reserve']
    return min(cap, snapshot['balance'], limits['max_final_bid'] if limits['max_final_bid'] is not None else cap)


def final_bid_cap(snapshot: dict[str, Any]) -> int | None:
    if snapshot.get('decision_mode') == 'lie_flat':
        return 0
    if snapshot.get('balance') is None or snapshot.get('spent_this_match') is None:
        return None
    assessed_value = reference_target(snapshot)
    return usable_cap(snapshot, assessed_value) if assessed_value is not None else None


def can_take_clue(snapshot: dict[str, Any], card: dict[str, Any], field: str) -> bool:
    price, balance = card.get(field), snapshot.get('balance')
    if (card.get('available') is not True or type(price) is not int or price < 0
            or balance is None or price > min(balance, card['clue_cap'])):
        return False
    if snapshot.get('decision_mode') == 'hybrid_rl' and 'rl_allow' in card:
        return bool(card['rl_allow'])
    if 'miyabi' in snapshot:
        threshold = 1 if price == 0 else 2 if field == 'price' else 6
        return card['information_score'] >= threshold
    if 'yeshunguang' in snapshot:
        threshold = 1 if price == 0 else 3 if field == 'price' else 7
        return card['information_score'] >= threshold
    return True


def _clue_sort_key(snapshot: dict[str, Any], card: dict[str, Any], field: str) -> tuple[Any, ...]:
    price = card.get(field)
    price_val = price if type(price) is int else 10**12
    if snapshot.get('decision_mode') == 'hybrid_rl' and 'rl_utility' in card:
        return (float(card['rl_utility']), bool(card.get('outbid_self')), -price_val, -card['slot'])
    if 'yeshunguang' in snapshot:
        return (card['information_score'], card.get('category_gain', 0.0),
                bool(card.get('outbid_self')), -price_val, -card['slot'])
    return (card.get('category_gain', 0.0), card['information_score'],
            bool(card.get('outbid_self')), -price_val, -card['slot'])


def select_auction_clue(snapshot: dict[str, Any]) -> tuple[dict[str, Any], str | None] | None:
    """竞拍线索选卡：优先拍第一优先级；若第一优先级价格超过设定上限，自动转拍第二优先级。"""
    balance = snapshot.get('balance')
    if balance is None:
        return None
    candidates = [
        card for card in snapshot.get('clue_candidates', [])
        if card.get('available') is True and type(card.get('next_bid')) is int and card['next_bid'] >= 0
    ]
    if not candidates:
        return None

    ranked = sorted(candidates, key=lambda c: _clue_sort_key(snapshot, c, 'next_bid'), reverse=True)
    if snapshot.get('decision_mode') == 'hybrid_rl':
        rl_allowed = [c for c in ranked if c.get('rl_allow') is True or c['next_bid'] == 0]
        if not rl_allowed:
            return None
        top = rl_allowed[0]
        if top['next_bid'] <= min(balance, top['clue_cap']):
            return top, None
        for backup in rl_allowed[1:]:
            if backup['next_bid'] <= min(balance, backup['clue_cap']):
                return backup, f"第 {top['slot']} 张超RL上限，转拍第二优先"
        return None

    primary_min = 7 if 'yeshunguang' in snapshot else 6
    fallback_min = 4

    top = ranked[0]
    top_cap = min(balance, top['clue_cap'])
    top_over_cap = top['next_bid'] > top_cap

    # 1. 第一优先级未超上限且达标 -> 直接拍第一优先级
    if not top_over_cap and (top['information_score'] >= primary_min or top['next_bid'] == 0):
        return top, None

    # 2. 第一优先级超出上限 -> 按排序顺延转拍第二优先级（允许次优阈值 >= 4，仍跳过 0~3 分重复/低效卡）
    if top_over_cap and len(ranked) >= 2:
        for backup in ranked[1:]:
            backup_cap = min(balance, backup['clue_cap'])
            if backup['next_bid'] <= backup_cap and (backup['information_score'] >= fallback_min or backup['next_bid'] == 0):
                return backup, f"第 {top['slot']} 张超上限，转拍第二优先"

    # 3. 常规兜底：在预算内找达到主阈值的最高优先级卡
    for card in ranked:
        if can_take_clue(snapshot, card, 'next_bid') and (card['information_score'] >= primary_min or card['next_bid'] == 0):
            return card, None
    return None


def best_category_gain(snapshot: dict[str, Any], field: str) -> float:
    if 'miyabi' not in snapshot and 'yeshunguang' not in snapshot:
        return 0.0
    return max((card.get('category_gain', 0.0) for card in snapshot['clue_candidates']
                if can_take_clue(snapshot, card, field)), default=0.0)


def prepare_policy(snapshot: dict[str, Any]) -> None:
    """按本场实际报价设置线索止价；终拍预算单独读取 UI 参考估值区间。"""
    cards = [dict(card) for card in snapshot.get('clue_candidates', [])]
    snapshot['clue_candidates'] = cards
    floor_prices = [card.get('price', card.get('opening_price')) for card in cards]
    visible_prices = [price for price in floor_prices if type(price) is int and price > 0]
    venue = snapshot.get('venue')
    venue_caps = snapshot['limits'].get('max_clue_bids') or {}
    venue_cap = venue_caps[venue] if venue in venue_caps and venue_caps[venue] is not None else None
    configured = venue_cap if venue_cap is not None else snapshot['limits'].get('max_clue_bid')
    miyabi = role_context(snapshot) if snapshot.get('decision_mode') != 'lie_flat' else None
    yeshunguang = yeshunguang_context(snapshot) if snapshot.get('decision_mode') != 'lie_flat' and miyabi is None else None
    snapshot.pop('miyabi', None)
    snapshot.pop('yeshunguang', None)
    if miyabi is not None:
        snapshot['miyabi'] = miyabi
    if yeshunguang is not None:
        snapshot['yeshunguang'] = yeshunguang
    for card, price in zip(cards, floor_prices):
        card.pop('role_note', None)
        card.pop('category_gain', None)
        text = card.get('description') or ''
        # 替换候选问号只用于识别它在问什么，不计入已知线索。
        candidate = parse_stat(re.sub(r'[?？]', '0', text, count=1), 'candidate')
        score = clue_rank(text, candidate, snapshot['confirmed_clues'])
        multiplier = 4
        if miyabi is not None:
            clean = re.sub(r'\s+', '', text)
            score, note = clue_priority(clean, candidate, score, miyabi)
            if coverage := category_clue_gain(clean, miyabi):
                gain, coverage_note = coverage
                card['category_gain'] = gain
                if gain > 0:
                    score, note = 16 + round(gain * 2), coverage_note
                elif not any(word in clean for word in ('轮廓', '品质', '完整信息')):
                    score, note = 0, coverage_note
            if note:
                card['role_note'] = note
            if snapshot['phase'] == 'CLUE_AUCTION':
                # 普通线索只报起拍价，补足估价的线索才适合追价。
                multiplier = 4 if score >= 11 else 2 if score >= 8 else 1
        elif yeshunguang is not None:
            clean = re.sub(r'\s+', '', text)
            score, note = yeshunguang_clue_priority(clean, candidate, score, yeshunguang)
            if coverage := yeshunguang_category_gain(clean, yeshunguang):
                gain, coverage_note = coverage
                card['category_gain'] = gain
                if gain > 0:
                    # 仅在未高于已揭示品类均价/全仓锁价时，按新增整类覆盖抬升分数
                    boost = 11 + round(gain * 3) if '完整信息' in clean else 9 + round(gain * 2)
                    if boost > score:
                        score, note = boost, coverage_note
                elif not any(word in clean for word in ('完整信息', '价值')):
                    score, note = 0, coverage_note
            if note:
                card['role_note'] = note
            if snapshot['phase'] == 'CLUE_AUCTION':
                multiplier = 4 if score >= 13 else 2 if score >= 9 else 1
        base_price = price if price is not None else min(visible_prices, default=0)
        cap = base_price * multiplier
        card['information_score'] = score
        card.pop('rl_allow', None)
        card.pop('rl_utility', None)
        if snapshot.get('decision_mode') == 'hybrid_rl' and snapshot['phase'] in {'CLUE_PURCHASE', 'CLUE_AUCTION'}:
            rl = hybrid_clue_evaluation(snapshot, card, phase=snapshot['phase'], base_price=base_price)
            if rl is not None:
                card['rl_allow'] = rl['allow']
                card['rl_utility'] = rl['utility']
                cap = rl['cap']
                if rl.get('note'):
                    prev_note = card.get('role_note')
                    card['role_note'] = f"{rl['note']}｜{prev_note}" if prev_note else rl['note']
        if venue_cap is not None:
            card['clue_cap'] = min(venue_cap, cap) if snapshot.get('decision_mode') == 'hybrid_rl' else venue_cap
        else:
            card['clue_cap'] = min(configured, cap) if configured is not None and cap else configured if configured is not None else cap
    snapshot['limits']['max_clue_bid'] = max((card['clue_cap'] for card in cards), default=configured or 0)


def clue_rank(text: str, candidate: dict[str, Any] | None, facts: list[dict[str, Any]]) -> int:
    if candidate:
        scope, qualifier, metric = candidate['scope'], candidate.get('qualifier'), candidate['metric']
        known = {fact['metric'] for fact in facts if fact['scope'] == scope and fact.get('qualifier') == qualifier}
        if metric in known or ('total_value' in known and metric in {'avg_per_item', 'avg_per_cell'}):
            return 0
        if metric == 'total_value':
            return 12 if scope == 'all' else 8 if qualifier in {'S', 'Z'} else 7
        partner = {'count': 'avg_per_item', 'avg_per_item': 'count', 'total_cells': 'avg_per_cell',
                   'avg_per_cell': 'total_cells'}.get(metric)
        if partner in known:
            return 11 if scope == 'all' else 8
        if scope == 'all':
            return 8 if metric in {'total_cells', 'avg_per_cell'} else 6
        return 5 if qualifier in {'S', 'Z'} else 3
    if '完整信息' in text:
        return 9 if '最高价值' in text or '最高品质' in text else 7 if '品类' in text else 6
    if any(word in text for word in ('最高价值', '最高品质', 'S级', 'Z级')):
        return 5
    if '所有藏品的轮廓' in text:
        return 6
    sample = re.search(r'随机显示\s*(\d+)\s*件藏品', text)
    if sample:
        attributes = sum(label in text for label in ('轮廓', '品质', '品类'))
        return min(7, 1 + attributes + int(sample[1]) // 2)
    return 2


def local_advice(snapshot: dict[str, Any]) -> dict[str, Any]:
    allowed, phase = snapshot['allowed_actions'], snapshot['phase']
    if snapshot.get('decision_mode') == 'lie_flat' and phase in LIVE_PHASES:
        if 'CONTINUE' in allowed:
            reason = '跳过购买线索。' if phase == 'CLUE_PURCHASE' else '收下公共线索，继续。'
            return result(snapshot, 'CONTINUE', reason)
        if 'PASS' in allowed:
            reason = '跳过线索竞拍。' if phase == 'CLUE_AUCTION' else '跳过终拍出价，等待结算。'
            return result(snapshot, 'PASS', reason)
        return result(snapshot, 'WAIT', '等待下一个阶段。')
    if phase == 'EARLY_TRANSITION':
        return result(snapshot, 'WAIT', '抢拍已触发，保留已读线索，按提前决拍重新估价。')
    if phase == 'CLUE_AUCTION' and snapshot.get('leading_clue') is not None:
        slot = snapshot['leading_clue']
        return result(snapshot, 'WAIT', f'第 {slot} 张线索当前领先，等其他人报价。')
    if 'REVIEW' in allowed:
        settlement = snapshot.get('settlement', {})
        box, own = settlement.get('box_value'), settlement.get('personal_net')
        description = f'盲盒价值 {box:,}。' if box is not None else '结算箱值待核对。'
        if own is not None:
            description += f'个人净收益 {own:+,}。'
        return result(snapshot, 'REVIEW', description)
    if 'BID_FINAL' in allowed:
        prices = snapshot['final_auction']['legal_bids']
        budget_basis = bid_basis_text(snapshot)
        if snapshot.get('final_bid_strategy') == 'dynamic_rl':
            dec = snapshot['final_auction'].get('dynamic_rl_decision') or {}
            bid_val = dec.get('amount', prices[0])
            bid_cap = dec.get('max_amount', prices[-1])
            tag = dec.get('tag') or 'RL动态博弈'
            return result(snapshot, 'BID_FINAL', budget_basis + f'{tag}，报价 {bid_val:,}。',
                          value=bid_val, cap=bid_cap)
        if snapshot.get('final_bid_strategy') == 'one_shot':
            return result(snapshot, 'BID_FINAL', budget_basis + '报到最高可达上限，被超出后不再追价。',
                          value=prices[-1], cap=prices[-1])
        return result(snapshot, 'BID_FINAL', budget_basis + '逐步加价，从最低合法报价开始。',
                      value=prices[0], cap=prices[-1])
    if phase == 'FINAL_AUCTION' and not snapshot.get('panel') and (snapshot.get('seconds_left') or 0) >= 2:
        final = snapshot['final_auction']
        if final.get('is_leading'):
            return result(snapshot, 'WAIT', '当前已领先，等待对手报价。')
        if final.get('remaining_bids') == 0:
            return result(snapshot, 'PASS', '终拍出价次数已用完。')
        minimum, balance = final.get('minimum_bid'), snapshot.get('balance')
        if minimum is not None and balance is not None and minimum > balance:
            return result(snapshot, 'PASS', f'最低出价 {minimum:,} 已超过剩余余额 {balance:,}。')
        missing = [field for field, value in (
            ('final_auction.minimum_bid', final.get('minimum_bid')), ('final_auction.own_bid', final.get('own_bid')),
            ('final_auction.remaining_bids', final.get('remaining_bids')),
            ('spent_this_match', snapshot['spent_this_match']), ('balance', snapshot.get('balance')),
        ) if value is None]
        if missing:
            return result(snapshot, 'WAIT', '缺少可核实的成本、估值或报价，先等线索。', confidence='low', missing=missing)
        cap = final_bid_cap(snapshot)
        if cap is None:
            return result(snapshot, 'WAIT', '等待所选估值依据或本局投入。', confidence='low',
                          missing=['valuation_source', 'spent_this_match'])
        if snapshot.get('final_bid_strategy') == 'dynamic_rl':
            dec = final.get('dynamic_rl_decision') or {}
            if dec.get('action') == 'WAIT':
                return result(snapshot, 'WAIT', dec.get('tag') or 'RL动态博弈·等待更佳出价时机。')
            if dec.get('action') == 'PASS' and dec.get('tag'):
                return result(snapshot, 'PASS', bid_basis_text(snapshot) + f"{dec['tag']}（最低出价 {minimum:,}）。")
        if cap >= minimum and (snapshot.get('seconds_left') or 0) > 5:
            return result(snapshot, 'WAIT', f'终拍保留次数，等待最后 5 秒再出价（当前剩 {snapshot.get("seconds_left")} 秒）。')
        return result(snapshot, 'PASS', bid_basis_text(snapshot) + f'最低出价 {minimum:,} 已超过上限 {max(cap, 0):,}。')
    if 'BUY_CLUE' in allowed:
        cards = [card for card in snapshot['clue_candidates'] if can_take_clue(snapshot, card, 'price')]
        if cards:
            card = max(cards, key=lambda c: _clue_sort_key(snapshot, c, 'price'))
            description = card.get('description') or f"第 {card['slot']} 张线索（文字未完整识别）"
            note = card.get('role_note')
            reason = f'{note}｜{description}' if note else description
            return result(snapshot, 'BUY_CLUE', reason[:70], slot=card['slot'], value=card['price'], cap=None)
    if 'BID_CLUE' in allowed:
        picked = select_auction_clue(snapshot)
        if picked is not None:
            card, fallback_note = picked
            description = card.get('description') or f"第 {card['slot']} 张线索（文字未完整识别）"
            parts = [p for p in (fallback_note, card.get('role_note'), description) if p]
            reason = '｜'.join(parts)
            return result(snapshot, 'BID_CLUE', reason[:70], slot=card['slot'], value=card['next_bid'],
                          cap=min(snapshot['balance'], card['clue_cap']))
    if 'EARLY_AUCTION' in allowed and snapshot.get('round', 0) == 4:
        early = snapshot['early_auction']
        return result(snapshot, 'EARLY_AUCTION', '第4回合已有估值支撑，按画面费用提前进入决拍。', value=early['fee'])
    if 'CONTINUE' in allowed:
        if phase == 'PUBLIC_CLUE':
            return result(snapshot, 'CONTINUE', '读取已有线索后继续。')
        reason = '本轮购买次数已用完。' if snapshot.get('remaining_purchases') == 0 else '当前可买线索超出预算。'
        if 'miyabi' in snapshot and snapshot.get('remaining_purchases') != 0:
            reason = '雅：当前可购线索价值低、重复或超出预算，保留硬币。'
        elif 'yeshunguang' in snapshot and snapshot.get('remaining_purchases') != 0:
            reason = '叶瞬光：当前可购线索重复、缺少配对或收益偏低，保留硬币。'
        return result(snapshot, 'CONTINUE', reason)
    if 'PASS' in allowed:
        return result(snapshot, 'PASS', '本轮线索信息增量较小，或当前没有可用竞拍卡。')
    if phase == 'CLUE_PURCHASE' and not snapshot.get('panel') and (snapshot.get('seconds_left') or 0) >= 3:
        return result(snapshot, 'WAIT', '等待购卡次数、卡片和购买按钮显示完整。')
    return result(snapshot, 'WAIT', '查看线索后关闭面板，再读取当前阶段。' if snapshot.get('panel')
                  else GUIDANCE.get(phase, '当前阶段末尾，等待下一阶段。'))
