from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Any

from .advice import LIVE_PHASES
from .board import bounds
from .catalog_valuation import price_index
from .item_details import DETAIL_CLOSE, item_key
from .reader import VENUES, VENUE_X


@dataclass(frozen=True)
class FinalSubmission:
    value: int
    highest_bid: int
    remaining_bids: int
    step: int
    direct: bool

    def matches(self, live: dict[str, Any]) -> bool:
        balance = live.get('balance')
        minimum = live.get('minimum_bid')
        if (balance is None or self.value > balance or minimum is None or self.value < minimum
                or live.get('highest_bid') != self.highest_bid or live.get('step') != self.step
                or live.get('remaining_bids') != self.remaining_bids or self.remaining_bids <= 0
                or (live.get('seconds_left') or 0) < 1 or '已领先' in live.get('submit_label', '')):
            return False
        if self.direct:
            return bool(live.get('minimum_button') and self.value == minimum)
        return bool(live.get('confirm_button') and live.get('pending_bid') == self.value)


@dataclass(frozen=True)
class EarlyRequest:
    match_id: str
    round_id: int | None
    phase: str
    fee: int
    balance: int
    spent: int
    attempt: int = 1
    opened_at: float = 0.0
    submitted_at: float | None = None


@dataclass(frozen=True)
class Command:
    name: str
    point: tuple[int, int]
    token: tuple[Any, ...]
    drag_from: tuple[int, int] | None = None
    spend_once: bool = False
    final_bid: FinalSubmission | None = None
    early_request: EarlyRequest | None = None
    early_dialog: tuple[str, int | None] | None = None
    inspect_item: tuple[int, int, int, int, str] | None = None


@dataclass(frozen=True)
class MatchResult:
    duration_seconds: float | None
    personal_net: int | None


def settlement_revealed(settlement: dict[str, Any]) -> bool:
    box, cost, winner_net, personal_net = (settlement.get(key) for key in ('box_value', 'winner_total_cost', 'winner_net', 'personal_net'))
    others = settlement.get('other_net_by_seat') or {}
    return (all(type(amount) is int for amount in (box, cost, winner_net, personal_net))
            and box - cost == winner_net and len(others) == 3 and all(type(amount) is int for amount in others.values()))


class AuctionCycle:
    def __init__(self, settings: dict[str, Any]) -> None:
        self.target = '叶瞬光' if settings['character'] == 'auto' else settings['character']
        self.lie_flat = settings.get('decision_mode') == 'lie_flat'
        self.venue = settings['venue']
        self.limit = settings['matches']
        self.max_total_loss = settings.get('max_total_loss') or 0
        self.final_bid_strategy = settings['final_bid_strategy']
        self.keep_diamond_loot = settings.get('keep_diamond_loot', False) is True
        self.keep_keycard_loot = settings.get('keep_keycard_loot', False) is True
        self.match_reject_rules = settings.get('match_reject_rules', [])
        self.match_ready_since: float | None = None
        self.rejected_match = False
        self.one_shot_submitted: set[str] = set()
        self.count = 0
        self.settled: set[str] = set()
        self.match_started: tuple[str, float] | None = None
        self.settlement_seen: tuple[str, float] | None = None
        self.previous_settlement: dict[str, Any] | None = None
        self.last_result: MatchResult | None = None
        self.known_net_count = 0
        self.total_net = 0
        self.paid: set[tuple[Any, ...]] = set()
        self.recent: tuple[Any, ...] | None = None
        self.last_send = 0.0
        self.attempts = 0
        self.scanned: set[tuple[Any, ...]] = set()
        self.panel_tabs: set[str] = set()
        self.panel_trigger: tuple[Any, ...] | None = None
        self.scroll_to_top = False
        self.confirmed_skill: str | None = None
        self.pending_skill: str | None = None
        self.pending_early: EarlyRequest | None = None
        self.early_disabled_match: str | None = None
        self.recovery_note: str | None = None
        self.locked = False
        self.stop_reason: str | None = None
        self.completed = False
        self.completion_reason: str | None = None
        self.detail_request: Command | None = None
        self.detail_opened_at = 0.0
        self.detail_seen = False
        self.detail_stage: tuple[Any, ...] | None = None
        self.inspected_items: set[tuple[int, int, int, int, str]] = set()
        self.inspect_match_id: str | None = None

    def should_stop(self) -> bool:
        if self.limit and self.count >= self.limit:
            return True
        if self.max_total_loss and self.known_net_count > 0 and -self.total_net >= self.max_total_loss:
            return True
        return False

    def track_item_details(self, raw: dict[str, Any], match_id: str, round_id: int | None, now: float) -> None:
        request = self.detail_request
        if request is None:
            return
        if request.token[:2] != (match_id, round_id) or raw['phase'] in {
            'ROUND_TRANSITION', 'EARLY_TRANSITION', 'EARLY_STAGE', 'SETTLEMENT', 'LOOT_SELECTION', 'LOOT_CONFIRM', 'LOBBY',
        } or (raw['phase'] in LIVE_PHASES and raw['phase'] != request.token[2]):
            self.detail_request = None
        elif raw.get('panel') == 'ITEM_DETAILS' and (self.detail_seen or now - self.detail_opened_at < 2.5):
            self.detail_seen = True
            raw['item_detail_target'] = request.inspect_item
        elif self.detail_seen:
            self.detail_request = None

    def command(self, raw: dict[str, Any], snap: dict[str, Any], advice: dict[str, Any], now: float) -> Command | None:
        phase = raw['phase']
        match_id = snap['match_id']
        round_id = snap['round']
        seconds = raw.get('seconds_left') or 0
        if phase in {'LOBBY', 'MATCHING'}:
            self.match_ready_since = None
            if self.rejected_match:
                self.recent = None
                self.rejected_match = False

        if phase in LIVE_PHASES | {'ROUND_TRANSITION', 'EARLY_TRANSITION', 'EARLY_STAGE', 'EARLY_CONFIRM'}:
            if self.match_started is None or self.match_started[0] != match_id:
                self.match_started = (match_id, now)
        if phase in {'SETTLEMENT', 'LOOT_SELECTION', 'LOOT_CONFIRM'} and match_id not in self.settled:
            if self.settlement_seen is None or self.settlement_seen[0] != match_id:
                self.settlement_seen = (match_id, now)
                self.previous_settlement = None
            ended = self.settlement_seen[1]
            settlement = raw.get('settlement') or {}
            ready = settlement_revealed(settlement) and settlement == self.previous_settlement
            self.previous_settlement = settlement
            # 结算页会滚动加总箱值，等四个位置的收益都出现并复读一致。
            if phase == 'SETTLEMENT' and not ready and now - ended < 5:
                return None
            net = settlement['personal_net'] if ready else None
            started = self.match_started
            duration = round(ended - started[1], 3) if started and started[0] == match_id else None
            self.last_result = MatchResult(duration, net)
            if net is not None:
                self.known_net_count += 1
                self.total_net += net
            self.settled.add(match_id)
            self.count += 1

        def click(name: str, point: tuple[int, int], *revision: Any, paid: bool = False,
                  final_bid: FinalSubmission | None = None, early_request: EarlyRequest | None = None,
                  early_dialog: tuple[str, int | None] | None = None,
                  inspect_item: tuple[int, int, int, int, str] | None = None) -> Command | None:
            token = (match_id, round_id, phase, '提交终拍出价' if final_bid else name, *revision)
            if paid and token in self.paid:
                return None
            if token == self.recent:
                if self.attempts >= 3 or now - self.last_send < 1.7:
                    return None
            return Command(name, point, token, spend_once=paid, final_bid=final_bid,
                           early_request=early_request, early_dialog=early_dialog, inspect_item=inspect_item)

        if phase in {'EARLY_TRANSITION', 'EARLY_STAGE', 'FINAL_AUCTION'}:
            self.early_disabled_match = match_id
        request = None if self.lie_flat else self.pending_early
        if request and (request.match_id != match_id or phase in {'EARLY_TRANSITION', 'EARLY_STAGE', 'FINAL_AUCTION', 'SETTLEMENT', 'LOOT_SELECTION', 'LOOT_CONFIRM'}):
            self.pending_early = request = None
        if phase == 'EARLY_CONFIRM':
            confirmed_fee = raw.get('payment')
            if request and request.round_id == round_id and confirmed_fee == request.fee and self.early_disabled_match != match_id:
                if request.submitted_at is None and raw.get('confirm'):
                    return click('确认提前竞拍', raw['confirm'], request.fee, request.attempt, paid=True,
                                 early_dialog=('confirm', request.fee))
                since = request.submitted_at if request.submitted_at is not None else request.opened_at
                if now - since < 2.5:
                    return None
                self.abandon_early(match_id, '抢拍确认未推进，取消弹窗后继续本局。')
            else:
                self.abandon_early(match_id, '抢拍弹窗与本方请求不匹配，取消后继续本局。')
            if raw.get('cancel'):
                return click('取消提前竞拍', raw['cancel'], early_dialog=('cancel', None))
            return None

        panel = raw.get('panel')
        if panel == 'ITEM_DETAILS':
            if self.detail_request and not raw.get('item_detail') and seconds >= 7 and now - self.detail_opened_at < 1.5:
                return None
            return click('关闭藏品详情', DETAIL_CLOSE, panel)
        if self.detail_request:
            if now - self.detail_opened_at < 1.5:
                return None
            self.detail_request = None
        if panel:
            if self.panel_trigger is not None:
                self.panel_tabs.add(panel)
                if 'RECORD' not in self.panel_tabs:
                    return click('读取线索记录', (1152, 94), self.panel_trigger)
                if 'TABLE' not in self.panel_tabs:
                    return click('读取线索表格', (1390, 94), self.panel_trigger)
                self.scanned.add(self.panel_trigger)
            return click('关闭已有线索', (1773, 94), panel)

        if phase == 'AUCTION_HUB':
            return click('进入拍卖大亨', (1500, 742))
        if phase == 'LOBBY':
            if self.locked:
                self.stop_reason = '所选拍卖场未解锁。'
                return None
            if self.limit and self.count >= self.limit:
                self.completed = True
                self.completion_reason = f'已完成 {self.count} 局并返回大厅'
                return None
            if self.max_total_loss and self.known_net_count > 0 and -self.total_net >= self.max_total_loss:
                self.completed = True
                self.completion_reason = f'累计净亏损 {-self.total_net:,} 已达到止损上限 {self.max_total_loss:,}，返回大厅自动停止'
                return None
            self.pending_early = None
            selected = raw.get('venue')
            if self.venue != 'follow' and selected != self.venue:
                return click(f'选择{self.venue}', (VENUE_X[VENUES.index(self.venue)], 560), selected)
            current = raw.get('character', {})
            if current.get('name') != self.target and (not self.confirmed_skill or current.get('skill') != self.confirmed_skill):
                return click('打开角色选择', (1783, 900))
            fee, balance = raw.get('entry_fee'), raw.get('lobby_balance')
            if not selected or fee is None or balance is None:
                return None
            if balance < fee:
                self.stop_reason = '当前余额不足以支付入场费。'
                return None
            self.scroll_to_top = False
            return click('匹配', (1728, 1061), selected, fee)
        if phase == 'VENUE_LOCKED':
            self.locked = True
            return click('关闭场次未解锁提示', (960, 681))
        if phase == 'CHARACTER_SELECT':
            if raw.get('pending_character') == self.target:
                self.pending_skill = raw.get('pending_skill') or None
                return click('确定角色', (1344, 848), self.target)
            point = raw.get('character_buttons', {}).get(self.target)
            if point:
                return click(f'选中{self.target}', point)
            thumb = raw.get('character_scroll')
            if thumb:
                top, bottom = thumb
                middle = (top + bottom) // 2
                if bottom >= 828 and not self.scroll_to_top:
                    self.scroll_to_top = True
                    command = click('拖动角色列表到顶部', (1063, 389), top, bottom)
                    return Command(command.name, command.point, command.token, (1063, middle)) if command else None
                if bottom < 844:
                    command = click('下滑角色列表', (1063, 852), top, bottom)
                    return Command(command.name, command.point, command.token, (1063, middle)) if command else None
            return None
        if phase == 'MATCH_READY':
            if self.match_reject_rules:
                if self.match_ready_since is None:
                    self.match_ready_since = now
                characters = raw.get('match_characters', [None] * 4)
                if self.rejected_match or any(
                    characters.count(rule['character']) >= rule['minimum'] for rule in self.match_reject_rules
                ):
                    self.rejected_match = True
                    if point := raw.get('reject_match'):
                        return click('拒绝匹配', point)
                    return None
                unknown = characters.count(None)
                if unknown and now - self.match_ready_since < 1.3 and any(
                    characters.count(rule['character']) + unknown >= rule['minimum'] for rule in self.match_reject_rules
                ):
                    return None
            return click('准备', (1116, 824))
        if phase in {'ROUND_TRANSITION', 'EARLY_TRANSITION'}:
            return click('通过抢拍提示' if phase == 'EARLY_TRANSITION' else '通过回合提示', (960, 527))
        if phase == 'FINAL_BID_TOO_LOW':
            return click('确认出价过低提示', raw.get('confirm') or (960, 660))
        if phase == 'SETTLEMENT':
            return click('结算下一步', (962, 913)) if raw.get('next') else None
        if phase == 'LOOT_SELECTION':
            loot = next((item for item in raw.get('loot', []) if not item['selected'] and (
                (self.keep_diamond_loot and item.get('diamond')) or (self.keep_keycard_loot and item.get('keycard'))
            )), None)
            if loot:
                name = '选中房卡' if loot.get('keycard') else '选中钻石角标藏品'
                return click(name, loot['point'], loot['row'], loot['col'])
            return click(raw.get('confirm_label') or '带出下一步', (1115, 860)) if raw.get('next') else None
        if phase == 'LOOT_CONFIRM':
            return click('确认获得', (960, 760))
        if phase not in {'CLUE_PURCHASE', 'PUBLIC_CLUE', 'CLUE_AUCTION', 'FINAL_AUCTION'}:
            return None

        if self.lie_flat:
            if phase in {'CLUE_PURCHASE', 'PUBLIC_CLUE'} and raw.get('continue_button') and seconds >= 2:
                return click('继续', (1644, 1031))
            return None

        action = advice['action']
        value = advice['amount']
        early = raw.get('early_auction', {})
        if request:
            since = request.submitted_at if request.submitted_at is not None else request.opened_at
            if now - since < 2.0:
                return None
            if (request.attempt == 1 and request.round_id == round_id and request.phase == phase
                    and raw.get('balance') == request.balance and raw.get('ui_spent') == request.spent
                    and early.get('available') and early.get('fee') == request.fee
                    and action == 'EARLY_AUCTION' and value == request.fee and seconds >= 5):
                retry = replace(request, attempt=2, submitted_at=None)
                return click('重试提前竞拍', (989, 1047), retry.fee, retry.attempt, early_request=retry)
            self.abandon_early(match_id, '抢拍结果未确认，已停止本局的额外抢拍请求。')

        remaining = raw.get('remaining_purchases')
        if self.inspect_match_id != match_id:
            self.inspect_match_id = match_id
            self.inspected_items.clear()
        stage = (match_id, round_id, phase)
        if (seconds >= 10 and round_id is not None and stage != self.detail_stage
                and snap.get('valuation_source') != 'screen' and action == 'CONTINUE'
                and (phase == 'PUBLIC_CLUE' or phase == 'CLUE_PURCHASE' and remaining == 0)):
            if item := self.item_to_inspect(snap):
                key = item_key(item)
                x1, y1, x2, y2 = bounds(item['row'], item['col'], item['height'], item['width'])
                self.detail_stage = stage
                return click('查看藏品详情', ((x1 + x2) // 2, (y1 + y2) // 2), key, inspect_item=key)
        # 新回合先补读上一轮竞拍到的整类揭示，避免按过期的覆盖范围买卡。
        review_categories = (phase == 'CLUE_PURCHASE' and round_id is not None and round_id > 1 and remaining != 0
                             and bool((snap.get('miyabi') or {}).get('categories_missing')))
        review_key = (match_id, round_id, phase, '购买前读品类' if review_categories else remaining)
        read_clues = (review_categories or phase == 'PUBLIC_CLUE' or (phase == 'CLUE_PURCHASE' and remaining == 0)
                      or (phase == 'FINAL_AUCTION' and seconds >= 12 and advice['action'] == 'WAIT'
                          and not snap.get('local_valuation') and not raw.get('final_auction', {}).get('is_leading')))
        if raw.get('record_button') and read_clues and seconds >= 7 and review_key not in self.scanned:
            point = (1482, 1034) if phase == 'CLUE_AUCTION' else (948, 1037) if phase == 'FINAL_AUCTION' else (1323, 1034)
            command = click('打开已有线索', point, review_key)
            if command:
                self.panel_trigger = review_key
                self.panel_tabs.clear()
                return command
        if seconds < 2:
            return None
        if action == 'EARLY_AUCTION' and self.early_disabled_match != match_id:
            balance, spent = raw.get('balance'), raw.get('ui_spent')
            if (type(value) is int and balance is not None and 0 < value <= balance and spent is not None
                    and early.get('available') and early.get('fee') == value):
                opening = EarlyRequest(match_id, round_id, phase, value, balance, spent)
                return click('发起提前竞拍', (989, 1047), value, opening.attempt, early_request=opening)
        if action in {'BUY_CLUE', 'BID_CLUE'}:
            if action == 'BID_CLUE' and raw.get('leading_clue') is not None:
                return None
            card = next((c for c in raw.get('clue_candidates', []) if c['slot'] == advice['clue_slot']), None)
            if card and card['available'] and card.get('price' if action == 'BUY_CLUE' else 'next_bid') == value:
                return click('购买线索' if action == 'BUY_CLUE' else '竞价线索', (1688, 447 + 216 * (card['slot'] - 1)),
                             card['slot'], value, card['description'], raw.get('remaining_purchases'), paid=True)
        if raw.get('continue_button') and action in {'PASS', 'CONTINUE'}:
            if phase == 'CLUE_PURCHASE' and (action != 'CONTINUE' or 'CONTINUE' not in snap['allowed_actions']):
                return None
            return click('继续', (1644, 1031))
        if action == 'BID_FINAL':
            if self.final_bid_strategy == 'one_shot' and match_id in self.one_shot_submitted:
                return None
            if self.recent and self.recent[3] == '打开已有线索' and now - self.last_send < 1.0:
                return None
            info = raw.get('final_auction', {})
            balance, highest, remaining = raw.get('balance'), info.get('highest_bid'), info.get('remaining_bids')
            minimum = info.get('minimum_bid')
            if (value is None or balance is None or value > balance or highest is None or not remaining
                    or minimum is None or value < minimum or info.get('is_leading') is not False
                    or value not in snap.get('final_auction', {}).get('legal_bids', [])):
                return None
            pending, step = info.get('pending_bid'), info.get('step')
            if not step:
                return None
            direct = value == minimum and info.get('minimum_button') is True and pending != value
            if direct or (pending == value and info.get('confirm_button')):
                submission = FinalSubmission(value, highest, remaining, step, direct)
                name, point = ('最低出价', (1318, 1030)) if direct else ('确认出价', (1648, 1030))
                return click(name, point, value, highest, remaining, paid=True, final_bid=submission)
            if pending is None:
                return None
            if pending < value:
                gap = value - pending
                large = info.get('large_step')
                if large and large <= gap and (gap - large) % step == 0 and info.get('large_raise_button'):
                    return click('调高大档出价', (1694, 840), pending, value, balance)
                if gap % step == 0 and info.get('small_raise_button'):
                    return click('调高出价', (1481, 840), pending, value, balance)
            if pending > value and (pending - value) % step == 0 and info.get('lower_button'):
                return click('调低出价', (1269, 840), pending, value, balance)
        return None

    def abandon_early(self, match_id: str, reason: str) -> None:
        self.pending_early = None
        if self.early_disabled_match != match_id:
            self.early_disabled_match = match_id
            self.recovery_note = reason

    def item_to_inspect(self, snapshot: dict[str, Any]) -> dict[str, Any] | None:
        index, _ = price_index()
        candidates = []
        for item in (snapshot.get('board') or {}).get('items', []):
            if (item['kind'] != 'outline' or item['quality'] not in ('S', 'Z')
                    or item.get('detail_prices') or item_key(item) in self.inspected_items):
                continue
            entry = index.get((item['category'], item['quality'], tuple(sorted((item['width'], item['height'])))))
            if entry is not None and entry[2] > entry[0]:
                candidates.append((entry[2] - entry[0], item))
        return max(candidates, key=lambda candidate: candidate[0])[1] if candidates else None

    def sent(self, command: Command, now: float) -> None:
        if command.token == self.recent:
            self.attempts += 1
        else:
            self.attempts = 1
        self.recent, self.last_send = command.token, now
        if command.inspect_item is not None:
            self.detail_request = command
            self.detail_opened_at = now
            self.detail_seen = False
            self.inspected_items.add(command.inspect_item)
        if command.spend_once:
            self.paid.add(command.token)
        if command.final_bid and self.final_bid_strategy == 'one_shot':
            self.one_shot_submitted.add(command.token[0])
        if command.name == '确定角色':
            self.confirmed_skill = self.pending_skill
        if command.early_request:
            self.pending_early = replace(command.early_request, opened_at=now)
        elif command.early_dialog and command.early_dialog[0] == 'confirm' and self.pending_early:
            self.pending_early = replace(self.pending_early, submitted_at=now)
