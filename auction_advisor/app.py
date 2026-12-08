from __future__ import annotations

import json
import logging
from concurrent.futures import Future, ThreadPoolExecutor
from pathlib import Path
from time import monotonic, strftime
from typing import TYPE_CHECKING, Any

import yaml
import win32gui
from one_dragon.base.geometry.point import Point
from one_dragon.base.operation.operation_edge import node_from
from one_dragon.base.operation.operation_node import operation_node
from one_dragon.base.operation.operation_round_result import OperationRoundResult
from one_dragon.utils.i18_utils import get_default_lang, gt
from one_dragon.utils.log_utils import log
from zzz_od.application.zzz_application import ZApplication

from . import const
from .advice import CATALOG_BID_BASIS, CLUE_FLOOR_BASIS, LIVE_PHASES, SPENDING, MatchMemory, final_bid_cap, local_advice
from .automation import AuctionCycle, Command
from .clue_results import EN_TEXT as CLUE_RESULT_EN_TEXT
from .clue_results import ClueResultTracker
from .deepseek import ModelError, checked_advice, load_key, request_advice
from .entry import EnterAuctionEvent
from .hybrid_policy import hybrid_assessment
from .item_artwork import ItemArtworkIndex
from .item_details import resolve_item
from .journal import MatchJournal
from .reader import ScreenReader
from .settings import config_for
from .valuation_overlay import OverlayEstimate, ValuationOverlay

if TYPE_CHECKING:
    from cv2.typing import MatLike
    from one_dragon.base.operation.operation_base import OperationResult
    from zzz_od.context.zzz_context import ZContext


ASSETS = Path(__file__).parent / 'assets'
ACTION_LABELS = {'BUY_CLUE': '购买线索', 'BID_CLUE': '竞拍线索', 'BID_FINAL': '最终出价',
                 'CONTINUE': '继续', 'EARLY_AUCTION': '提前竞拍', 'WAIT': '等待', 'PASS': '跳过', 'REVIEW': '复盘'}


def auction_log(message: str, *, source: str | None = None, level: int = logging.INFO) -> None:
    label = f'拍卖大亨 · {source}' if source else '拍卖大亨'
    log.log(level, f'[{strftime("%H:%M:%S")}] 【{label}】{message}', stacklevel=2)


def format_duration(seconds: float) -> str:
    hours, rest = divmod(max(0, int(seconds)), 3600)
    minutes, seconds_left = divmod(rest, 60)
    return f'{hours:02d}:{minutes:02d}:{seconds_left:02d}'


def snapshot_signature(snapshot: dict[str, Any], *, for_model: bool = False) -> str:
    relevant = {key: value for key, value in snapshot.items() if key not in ('request_id', 'seconds_left')}
    if for_model and 'final_auction' in relevant:
        controls = {'pending_bid', 'submit_label', 'minimum_button', 'confirm_button', 'small_raise_button',
                    'large_raise_button', 'lower_button'}
        relevant['final_auction'] = {key: value for key, value in relevant['final_auction'].items() if key not in controls}
    return json.dumps(relevant, sort_keys=True, ensure_ascii=False, separators=(',', ':'))


def display_text(advice: dict[str, Any]) -> str:
    action = ACTION_LABELS[advice['action']]
    slot = advice['clue_slot']
    if slot:
        action += f'第 {slot} 张'
    value = advice['amount']
    cap = advice['max_amount']
    if value is not None:
        action += f' {value:,}'
    if cap is not None:
        action += f'，上限 {cap:,}'
    return f'{action}｜{advice["reason"]}'


class _HudNodeProxy:
    """包装 OneDragon 的 NodeStateProxy，仅替换顶部 HUD 展示的节点名而不改动状态机边表。"""

    def __init__(self, proxy: Any, label: str) -> None:
        self._proxy = proxy
        self._label = label

    @property
    def name(self) -> str:
        return self._label

    def __getattr__(self, item: str) -> Any:
        return getattr(self._proxy, item)


def concise_hud_action(
    snapshot: dict[str, Any],
    advice: dict[str, Any] | None = None,
    command: Command | None = None,
) -> str:
    """生成顶部状态栏显示的简洁精炼行为文本（4～10字）。"""
    if command is not None and command.name:
        if command.final_bid is not None:
            bid_val = getattr(command.final_bid, 'value', None)
            return f'终拍出价 {bid_val // 10_000}w' if isinstance(bid_val, int) and bid_val >= 10_000 else '终拍出价'
        return command.name[:12]
    phase = snapshot.get('phase') or 'UNCERTAIN'
    rnd = snapshot.get('round')
    r_prefix = f'R{rnd} ' if isinstance(rnd, int) and 1 <= rnd <= 4 else ''
    act = (advice or {}).get('action')

    if phase == 'AUCTION_HUB':
        return '进入拍卖大亨'
    if phase == 'LOBBY':
        return '大厅匹配'
    if phase == 'CHARACTER_SELECT':
        return '选择角色'
    if phase == 'MATCHING':
        return '匹配中'
    if phase == 'MATCH_READY':
        return '确认准备'
    if phase == 'WAITING_FOR_START':
        return '等待开局'
    if phase == 'CLUE_PURCHASE':
        return f'{r_prefix}买线索' if act == 'BUY_CLUE' else f'{r_prefix}跳过买卡' if act == 'CONTINUE' else f'{r_prefix}选线索'
    if phase == 'PUBLIC_CLUE':
        return f'{r_prefix}公共线索'
    if phase == 'CLUE_AUCTION':
        if snapshot.get('leading_clue') is not None:
            return f'{r_prefix}线索领先'
        return f'{r_prefix}拍线索' if act == 'BID_CLUE' else f'{r_prefix}跳过竞拍' if act == 'PASS' else f'{r_prefix}线索竞拍'
    if phase in {'EARLY_TRANSITION', 'EARLY_STAGE'}:
        return '进入抢拍'
    if phase == 'FINAL_BID_TOO_LOW':
        return '确认出价过低'
    if phase == 'FINAL_AUCTION':
        final = snapshot.get('final_auction') or {}
        if final.get('is_leading'):
            return '终拍领先'
        if act == 'BID_FINAL':
            val = (advice or {}).get('amount')
            return f'终拍出价 {val // 10_000}w' if isinstance(val, int) and val >= 10_000 else '终拍出价'
        if act == 'PASS':
            return '终拍放弃'
        sec = snapshot.get('seconds_left')
        return f'终拍待机({sec}s)' if isinstance(sec, int) else '终拍待机'
    if phase == 'SETTLEMENT':
        return '结算核对'
    if phase == 'LOOT_SELECTION':
        return '藏品带出'
    if phase == 'LOOT_CONFIRM':
        return '确认收获'
    return '等待画面'


class AuctionAdvisorApp(ZApplication):
    # 让 OneDragon 顶部状态栏跳过「指令[ 拍卖大亨助手 ]」，只展示「运行中 | 当前动作」
    display_name: str = '-'

    def __init__(self, ctx: ZContext, data_dir: Path) -> None:
        super().__init__(ctx=ctx, app_id=const.APP_ID, op_name=const.APP_NAME, need_check_game_win=False)
        self.data_dir: Path = data_dir
        self.memory: MatchMemory = MatchMemory()
        self.reader: ScreenReader | None = None
        self.pool: ThreadPoolExecutor | None = None
        self.future: Future[dict[str, Any]] | None = None
        self.active_signature: str | None = None
        self.model_signature: str | None = None
        self.sent_id: str | None = None
        self.sent_signature: str | None = None
        self.last_query_at: float = 0
        self.generation: int = 0
        self.sent_generation: int = -1
        self.status_text: str = ''
        self.hud_action_text: str = ''
        self.waiting_for_game: bool = False
        self.status_signature: tuple[str, str] | None = None
        self.key: str | None = None
        self.system_prompt: str = ''
        self.settings: dict[str, Any] = {}
        self.cycle: AuctionCycle | None = None
        self.journal = MatchJournal(self.data_dir / 'matches')
        self.model_advice: dict[str, Any] | None = None
        self.query_started = 0.0
        self.stage_since = 0.0
        self.stage_key: tuple[Any, ...] | None = None
        self.opening_bids: dict[int, int] = {}
        self.run_started = 0.0
        self.early_notice: tuple[str, str] | None = None
        self.logged_clue_match_id: str | None = None
        self.logged_clue_ids: set[str] = set()
        self.last_match_valuation: tuple[str, int] | None = None
        self.pending_box_value: tuple[str, int, int] | None = None
        self.logged_valuation_matches: set[str] = set()
        self.valuation_overlay: ValuationOverlay | None = None
        self.overlay_match_id: str | None = None
        self.overlay_estimate: OverlayEstimate | None = None
        self.overlay_bid_cap: int | None = None
        self.artwork_index: ItemArtworkIndex | None = None
        self.clue_results = ClueResultTracker()

    @property
    def current_execution_desc(self) -> str:
        return self.status_text

    @property
    def current_node(self) -> Any:
        proxy = super().current_node
        if (
            self.hud_action_text
            and self._current_node is not None
            and self._current_node.cn == '读取画面并给出建议'
        ):
            return _HudNodeProxy(proxy, self.hud_action_text)
        return proxy

    @operation_node(name='初始化拍卖助手', is_start_node=True, screenshot_before_round=False)
    def setup(self) -> OperationRoundResult:
        self.run_started = monotonic()
        self.memory = MatchMemory()
        self.clue_results = ClueResultTracker()
        self.active_signature = self.model_signature = self.status_signature = self.sent_signature = self.sent_id = None
        self.last_query_at = 0
        self.generation = 0
        self.sent_generation = -1
        self.status_text = ''
        self.hud_action_text = ''
        self.waiting_for_game = False
        self.model_advice = None
        self.early_notice = None
        self.logged_clue_match_id = None
        self.logged_clue_ids.clear()
        self.last_match_valuation = None
        self.pending_box_value = None
        self.logged_valuation_matches.clear()
        self.overlay_match_id = None
        self.overlay_estimate = None
        self.overlay_bid_cap = None
        self.journal = MatchJournal(self.data_dir / 'matches')
        self.stage_key = None
        try:
            self.settings = config_for(self.data_dir)
            self.system_prompt = (ASSETS / 'system-prompt.md').read_text(encoding='utf-8')
        except (ValueError, OSError, yaml.YAMLError):
            return self.round_fail('拍卖大亨助手配置或提示词无法读取')
        self.key = load_key() if self.settings['deepseek_enabled'] else None
        if self.key:
            self.pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix='auction_advice')
        self.reader = ScreenReader(self.ctx.ocr, ASSETS / 'glyphs')
        self.artwork_index = ItemArtworkIndex(self.data_dir / 'item-artwork')
        self.cycle = AuctionCycle(self.settings) if self.settings['automatic'] else None
        self.opening_bids = dict(self.settings['opening_bids'])
        if self.cycle:
            loss_text = f'，止损上限 {self.cycle.max_total_loss:,}' if self.cycle.max_total_loss else ''
            auction_log(f'自动运行，目标 {self.cycle.limit or "不限"} 局{loss_text}，角色 {self.cycle.target}。')
        else:
            auction_log('正在观察，建议显示在悬浮日志和应用运行日志。')
        if self.settings['decision_mode'] == 'lie_flat':
            auction_log('决策模式为躺平，按场次设置匹配，跳过买卡、抢拍及所有出价。')
        elif self.settings['decision_mode'] == 'hybrid_rl':
            auction_log('决策模式为混合模型（全链路 RL）。')
        elif not self.settings['deepseek_enabled']:
            auction_log('决策模式为纯算法。')
        elif self.key:
            auction_log('决策模式为 DeepSeek 参与。')
        else:
            auction_log('未读取到 DeepSeek API Key，本次使用纯算法。')
        return self.round_success()

    @node_from(from_name='初始化拍卖助手')
    @operation_node(name='进入拍卖活动页面', screenshot_before_round=False)
    def ensure_auction_screen(self) -> OperationRoundResult:
        if not self.settings['automatic']:
            return self.round_success('仅观察模式，跳过自动进入')
        if not self.game_is_foreground():
            return self.wait_for_game()
        assert self.reader is not None
        _, frame = self.ctx.controller.screenshot()
        if frame is not None:
            try:
                if self.reader.read(frame)['phase'] != 'UNCERTAIN':
                    return self.round_success('已在拍卖活动页面')
            except ValueError:
                pass
        auction_log('当前不在拍卖活动页面，正在参考贝果流程自动进入迷宫诡域活动页...')
        result = EnterAuctionEvent(self.ctx, self.reader).execute()
        if not result.success:
            return self.round_fail(result.status or '未能自动进入拍卖活动页面')
        auction_log('已进入拍卖活动页面，开始拍卖大亨流程。')
        return self.round_success()

    @node_from(from_name='进入拍卖活动页面')
    @operation_node(name='读取画面并给出建议', mute=True, screenshot_before_round=False)
    def observe(self) -> OperationRoundResult:
        assert self.reader is not None
        start = monotonic()
        if not self.game_is_foreground():
            return self.wait_for_game()
        _, frame = self.ctx.controller.screenshot()
        if not self.game_is_foreground():
            return self.wait_for_game()
        self.waiting_for_game = False
        raw = {'phase': 'UNCERTAIN'}
        if frame is not None:
            try:
                raw = self.reader.read(frame)
            except ValueError:
                pass
        if self.cycle:
            self.cycle.track_item_details(raw, self.memory.match_id, self.memory.round, start)
        if self.artwork_index is not None and frame is not None and (board := raw.get('board')):
            if not raw.get('panel'):
                self.artwork_index.identify(frame, board)
        if (self.cycle and self.cycle.confirmed_skill and raw['phase'] == 'LOBBY'
                and raw.get('character', {}).get('skill') == self.cycle.confirmed_skill):
            raw['character']['name'] = self.cycle.target
        final = raw.get('final_auction')
        if (self.memory.entry_fee is not None and final and final['highest_bid'] == 0
                and final.get('minimum_bid') and final.get('own_bid') == 0):
            self.opening_bids.setdefault(self.memory.entry_fee, final['minimum_bid'])
        starting_bid = self.opening_bids.get(self.memory.entry_fee)
        early = raw.get('early_auction')
        if early:
            if starting_bid is not None:
                early['starting_bid'] = starting_bid
            if self.cycle and self.cycle.early_disabled_match == self.memory.match_id:
                early['available'] = False
        safe_limits = self.settings['limits']
        snapshot = self.memory.update(raw, safe_limits, self.settings['valuation_ratio'],
                                      decision_mode=self.settings['decision_mode'],
                                      valuation_source=self.settings['valuation_source'],
                                      final_bid_strategy=self.settings['final_bid_strategy'])
        self.update_valuation_overlay(snapshot)
        reference = snapshot.get('ui_reference') or {}
        if (snapshot['phase'] not in {'SETTLEMENT', 'LOOT_SELECTION', 'LOOT_CONFIRM'}
                and type(reference.get('low')) is int):
            self.last_match_valuation = (snapshot['match_id'], reference['low'])
        self.record_valuation_accuracy(snapshot, raw)
        signature = snapshot_signature(snapshot)
        changed = signature != self.active_signature
        self.active_signature = signature
        model_signature = snapshot_signature(snapshot, for_model=True)
        if model_signature != self.model_signature:
            self.generation += 1
            self.model_signature = model_signature
            self.model_advice = None
        base = local_advice(snapshot)
        self.poll_model(snapshot, start)
        choice = self.model_advice or base
        self.hud_action_text = concise_hud_action(snapshot, choice)
        source = 'DeepSeek' if self.model_advice else '本地'
        if self.settings['decision_mode'] == 'lie_flat':
            source = '躺平'
        now = monotonic()
        bid_progress = (
            (raw.get('final_auction') or {}).get('highest_bid') if raw['phase'] == 'FINAL_AUCTION'
            else tuple(c.get('next_bid') for c in raw.get('clue_candidates') or ()) if raw['phase'] == 'CLUE_AUCTION'
            else None
        )
        stage_key = (raw['phase'], snapshot['match_id'], snapshot['round'], raw.get('panel'), bid_progress)
        if stage_key != self.stage_key:
            self.stage_key, self.stage_since = stage_key, now
        try:
            closing = bool(snapshot['phase'] == 'LOBBY' and self.cycle and self.cycle.should_stop())
            if changed:
                if snapshot['phase'] == 'LOBBY' and self.journal.match_id and self.cycle and self.journal.match_id in self.cycle.settled:
                    self.journal.write('return_lobby', {'completed': self.cycle.count})
                    self.journal.observe(snapshot | {'match_id': self.journal.match_id}, frame)
                if not closing:
                    self.journal.observe(snapshot, frame)
            answer = self.journal.record_box_answer(snapshot, frame)
            if answer is not None:
                actual = answer['settlement']['box_value']
                value = f'盲盒价值 {actual:,}' if actual is not None else '金额待核对'
                auction_log(f"已保存盲盒答案｜{value}｜识别到 {answer['board']['item_count']} 件藏品")
            self.record_new_clue_valuation(snapshot)
            self.record_clue_results(snapshot)
            if detail := snapshot.get('resolved_item_detail'):
                if self.artwork_index is not None and frame is not None:
                    item = resolve_item(raw['board'], detail, raw.get('item_detail_target'))
                    if item is not None:
                        self.artwork_index.learn(frame, item, detail)
                prices = detail['prices']
                value_text = f'{prices[0]:,}' if len(prices) == 1 else f'{prices[0]:,}～{prices[-1]:,}'
                auction_log(f"藏品详情｜第 {detail['row']} 行第 {detail['col']} 列，{detail['category']}，{value_text}")
                self.journal.write('item_detail', detail)
            self.record_early_auction(snapshot)
            if not closing and self.publish(choice, source) and self.journal.directory:
                self.journal.write('decision', {'source': source, 'advice': choice})
            result = self.run_cycle(raw, snapshot, choice, now, frame)
            if result is not None:
                return result
        except OSError as exc:
            auction_log(f'拍卖回放写入失败（{type(exc).__name__}）', level=logging.ERROR)
            return self.round_fail('无法写入拍卖对局记录')
        return self.round_wait(wait_round_time=max(0.05, 0.65 - (monotonic() - start)))

    def update_valuation_overlay(self, snapshot: dict[str, Any]) -> None:
        phase = snapshot['phase']
        if phase not in LIVE_PHASES:
            if phase in {'UNCERTAIN', 'ROUND_TRANSITION', 'EARLY_TRANSITION', 'EARLY_STAGE', 'FINAL_BID_TOO_LOW'} or self.overlay_match_id is None:
                return
            self.overlay_match_id = None
            self.overlay_estimate = None
            self.overlay_bid_cap = None
            if self.valuation_overlay is not None:
                self.valuation_overlay.updated.emit(False, None, None)
            return

        if self.overlay_match_id != snapshot['match_id']:
            self.overlay_match_id = snapshot['match_id']
            self.overlay_estimate = None
            self.overlay_bid_cap = None
        if (snapshot.get('valuation_source') == 'hybrid' or snapshot.get('decision_mode') == 'hybrid_rl') and (assessed := hybrid_assessment(snapshot)):
            catalog = snapshot.get('independent_valuation') or {}
            ui_ref = snapshot.get('ui_reference') or {}
            pred = assessed['predicted_value']
            if assessed['exact_override']:
                low, high, label = pred, pred, '混合模型'
            else:
                low = catalog.get('low') if isinstance(catalog.get('low'), int) else (
                    ui_ref.get('low') if isinstance(ui_ref.get('low'), int) else pred
                )
                high = catalog.get('catalog_maximum') if isinstance(catalog.get('catalog_maximum'), int) else (
                    catalog.get('high') if isinstance(catalog.get('high'), int) else (
                        ui_ref.get('high') if isinstance(ui_ref.get('high'), int) else None
                    )
                )
                label = '混合模型'
            self.overlay_estimate = OverlayEstimate(low, pred, high, label)
        elif selected := snapshot.get('bid_valuation'):
            basis = selected['basis']
            if basis == CATALOG_BID_BASIS:
                catalog = snapshot['independent_valuation']
                label = '图鉴估值'
                self.overlay_estimate = OverlayEstimate(selected['low'], catalog.get('average'),
                                                        catalog.get('catalog_maximum'), label)
            else:
                high = None if basis == CLUE_FLOOR_BASIS else selected['high']
                self.overlay_estimate = OverlayEstimate(selected['low'], None, high, basis)
        elif snapshot['decision_mode'] == 'lie_flat' and (reference := snapshot.get('ui_reference')):
            low, high = reference.get('low'), reference.get('high')
            if type(low) is int and type(high) is int and 0 <= low <= high:
                self.overlay_estimate = OverlayEstimate(low, None, high, '界面参考估值')
        if not snapshot.get('panel'):
            cap = final_bid_cap(snapshot)
            self.overlay_bid_cap = max(cap, 0) if cap is not None else None

        if self.valuation_overlay is None:
            self.valuation_overlay = ValuationOverlay.create()
        if self.valuation_overlay is not None:
            self.valuation_overlay.updated.emit(True, self.overlay_estimate, self.overlay_bid_cap)

    def record_clue_results(self, snapshot: dict[str, Any]) -> None:
        def translate(text: str) -> str:
            localized = gt(text)
            return CLUE_RESULT_EN_TEXT.get(text, text) if localized == text and get_default_lang() == 'en' else localized

        for event in self.clue_results.update(snapshot):
            round_id, kind = event['round'], event['kind']
            if kind == 'auction_empty':
                text = '第 {round} 回合未拍得线索' if event['auction_observed'] else '第 {round} 回合抢拍阶段未显示获拍线索'
                message = translate(text).format(round=round_id)
            else:
                action = translate('已购买线索' if kind == 'purchase' else '已拍得线索')
                slot = (translate('第 {slot} 张').format(slot=event['slot']) if event['slot'] is not None
                        else translate('原卡位待核对'))
                description = event['description'] or translate('线索文字待核对')
                price = f"{event['price']:,}" if event['price'] is not None else translate('价格待核对')
                message = translate('第 {round} 回合{action}｜{slot}｜{description}｜{price}').format(
                    round=round_id, action=action, slot=slot, description=description, price=price,
                )
            auction_log(message)
            self.journal.write('clue_result', event)

    def record_new_clue_valuation(self, snapshot: dict[str, Any]) -> None:
        match_id = snapshot['match_id']
        if self.logged_clue_match_id != match_id:
            self.logged_clue_match_id = match_id
            self.logged_clue_ids.clear()
        facts = snapshot.get('confirmed_clues', [])
        new_facts = [fact for fact in facts if fact.get('id') not in self.logged_clue_ids]
        self.logged_clue_ids.update(fact['id'] for fact in new_facts if fact.get('id'))
        if not new_facts:
            return
        metric_names = {'total_value': '总价值', 'total_cells': '总占格数', 'avg_per_cell': '格均价',
                        'count': '总件数', 'avg_per_item': '单件均价', 'highest_quality': '最高品质',
                        'category_revealed': '整类已揭示'}
        labels = []
        for fact in new_facts:
            scope = fact.get('qualifier') or ('全仓' if fact.get('scope') == 'all' else fact.get('scope', '线索'))
            metric = metric_names.get(fact.get('metric'), fact.get('metric', '线索'))
            labels.append(f"{fact.get('source', '线索')}·{scope}{metric}")
        reference = snapshot.get('ui_reference') or {}
        if type(reference.get('low')) is int and type(reference.get('high')) is int:
            estimate_text = f"参考估值 {reference['low']:,}～{reference['high']:,}"
        else:
            estimate_text = '左上角参考估值区间暂未识别'
        if independent := snapshot.get('independent_valuation'):
            if average := independent.get('average'):
                estimate_text += f"｜图鉴估值最低 {independent['low']:,}，去高价均值 {average:,}"
            else:
                estimate_text += f"｜独立估值 {independent['low']:,}～{independent['high']:,}"
            if independent.get('candidate_gaps'):
                estimate_text += f"（雅的金红候选 {len(independent['candidate_gaps'])} 格）"
        round_text = f"第 {snapshot['round']} 回合" if snapshot.get('round') is not None else '本局'
        auction_log(f"{round_text}获得新线索（{'、'.join(labels)}）｜{estimate_text}")
        self.journal.write('valuation_update', {'round': snapshot.get('round'), 'new_clues': new_facts,
                                                'ui_reference': reference,
                                                'independent_valuation': snapshot.get('independent_valuation')})

    def record_valuation_accuracy(self, snapshot: dict[str, Any], raw: dict[str, Any]) -> None:
        """在结算页比较稳定识别到的真实箱值与当局最后一次预估下限。"""
        match_id = snapshot['match_id']
        if snapshot['phase'] != 'SETTLEMENT' or match_id in self.logged_valuation_matches:
            return
        settlement = raw.get('settlement') or {}
        actual = settlement.get('box_value')
        if type(actual) is not int:
            self.pending_box_value = None
            return
        pending = self.pending_box_value
        if pending and pending[:2] == (match_id, actual):
            repeats = pending[2] + 1
        else:
            repeats = 1
        self.pending_box_value = (match_id, actual, repeats)
        if repeats < 2:
            return

        estimate_low = (self.last_match_valuation[1]
                        if self.last_match_valuation and self.last_match_valuation[0] == match_id else None)
        multiple = actual / estimate_low if estimate_low is not None and estimate_low > 0 else None
        if multiple is not None:
            text = f'结算估值复盘｜黑盒实际价值 {actual:,} / 预估下限 {estimate_low:,} = {multiple:.2f} 倍'
        elif estimate_low == 0:
            text = f'结算估值复盘｜黑盒实际价值 {actual:,}，预估下限为 0，无法计算比例'
        else:
            text = f'结算估值复盘｜黑盒实际价值 {actual:,}，预估下限不可用，比例待核对'
        auction_log(text)
        self.journal.write('valuation_accuracy', {'actual_box_value': actual,
                                                  'valuation_floor': estimate_low, 'multiple': multiple})
        self.logged_valuation_matches.add(match_id)
        self.pending_box_value = None

    def record_early_auction(self, snapshot: dict[str, Any]) -> None:
        phase = snapshot['phase']
        if not snapshot['early_final'] or phase not in {'EARLY_TRANSITION', 'EARLY_STAGE', 'FINAL_AUCTION'}:
            return
        match_id, round_id = snapshot['match_id'], snapshot['round']
        stage = snapshot.get('early_stage', {})
        initiator, seat = stage.get('initiator', 'unknown'), stage.get('seat')
        prior = self.early_notice
        if prior and prior[0] == match_id and (prior[1] != 'unknown' or initiator == 'unknown'):
            return
        round_text = f'第 {round_id} 回合｜' if round_id is not None else ''
        if initiator == 'other':
            player = f'其他玩家（{seat}P）' if seat is not None else '其他玩家'
            message = f'检测到{player}发起提前竞拍，即将进入终拍。'
        elif initiator == 'self':
            message = '检测到本方发起提前竞拍，即将进入终拍。'
        elif phase == 'FINAL_AUCTION':
            message = '已提前进入终拍，抢拍者待确认。'
        else:
            message = '检测到提前竞拍，即将进入终拍，正在确认抢拍者。'
        self.early_notice = (match_id, initiator)
        auction_log(round_text + message)
        detection = {'EARLY_TRANSITION': 'banner', 'EARLY_STAGE': 'stage', 'FINAL_AUCTION': 'round_skip'}[phase]
        self.journal.write('early_auction_detected', {'round': round_id, 'initiator': initiator, 'seat': seat,
                                                     'detection': detection})

    def run_cycle(self, raw: dict[str, Any], snapshot: dict[str, Any], choice: dict[str, Any], now: float,
                  frame: MatLike | None) -> OperationRoundResult | None:
        cycle = self.cycle
        if cycle is None:
            return None
        if self.sent_generation == self.generation and self.future is not None and not self.model_advice:
            if now - self.query_started < 2.3 and (snapshot.get('seconds_left') or 0) >= 6:
                return None
        before = cycle.count
        command = cycle.command(raw, snapshot, choice, now)
        if command is not None:
            self.hud_action_text = concise_hud_action(snapshot, choice, command)
        if cycle.recovery_note:
            auction_log(cycle.recovery_note, level=logging.WARNING)
            self.journal.write('recovery', {'round': snapshot['round'], 'phase': raw['phase'], 'reason': cycle.recovery_note})
            cycle.recovery_note = None
        if cycle.count != before:
            match = cycle.last_result
            assert match is not None
            duration = '待核对' if match.duration_seconds is None else format_duration(match.duration_seconds)
            income = '待核对' if match.personal_net is None else f'{match.personal_net:+,}'
            auction_log(f'第 {cycle.count} 局结算｜耗时 {duration}｜个人净收益 {income}')
            self.journal.write('completed_match', {'count': cycle.count, 'duration_seconds': match.duration_seconds,
                                                   'settlement': raw.get('settlement') if match.personal_net is not None else None})
        if cycle.completed:
            self.log_run_summary(cycle, now)
            return self.round_success(cycle.completion_reason or f'已完成 {cycle.count} 局并返回大厅')
        if cycle.stop_reason:
            return self.round_fail(cycle.stop_reason)
        if command and self.ctx.run_context.is_context_running:
            if self.journal.directory is None:
                self.journal.observe(snapshot, frame, force=True)
                mode = self.settings['decision_mode']
                self.journal.write('run_settings', {'valuation_ratio': self.settings['valuation_ratio'], 'limits': self.settings['limits'],
                                                     'valuation_source': self.settings['valuation_source'],
                                                     'final_bid_strategy': self.settings['final_bid_strategy'],
                                                     'decision_mode': mode if mode != 'deepseek' or self.key else 'local'})
            self.send_command(command, now)
        phase = raw['phase']
        if phase == 'EARLY_CONFIRM' and now - self.stage_since > 10:
            return self.round_fail('抢拍确认框未能关闭，已停止点击以避免重复扣费')
        max_wait = (
            180 if phase in {'MATCHING', 'WAITING_FOR_START'} or cycle.recent and cycle.recent[3:4] in {('匹配',), ('准备',)}
            else 90 if phase in {'FINAL_AUCTION', 'CLUE_AUCTION'}
            else 42
        )
        if now - self.stage_since > max_wait:
            return self.round_fail(f'拍卖画面长时间未推进（{phase}），已暂停点击')
        return None

    def log_run_summary(self, cycle: AuctionCycle, now: float) -> None:
        duration = round(now - self.run_started, 3)
        missing = cycle.count - cycle.known_net_count
        income_text = f'总净收益 {cycle.total_net:+,}'
        if missing:
            income_text = (f'已读净收益合计 {cycle.total_net:+,}' if cycle.known_net_count else '总净收益待核对')
            income_text += f'（{missing} 局收益待核对）'
        self.status_text = f'已完成 {cycle.count} 局｜总耗时 {format_duration(duration)}｜{income_text}'
        auction_log(self.status_text)
        self.journal.write('run_summary', {'completed_matches': cycle.count, 'duration_seconds': duration,
                                           'total_net': None if missing else cycle.total_net,
                                           'known_net': cycle.total_net if cycle.known_net_count else None,
                                           'missing_net_count': missing})

    def send_command(self, command: Command, now: float) -> None:
        controller = self.ctx.controller
        if not self.game_is_foreground():
            return
        if self.cycle and self.cycle.lie_flat and (command.spend_once or command.final_bid or command.early_request):
            return
        if command.inspect_item is not None:
            assert self.reader is not None
            _, frame = controller.screenshot()
            try:
                valid = frame is not None and self.reader.can_inspect_item(
                    frame, command.token[2], command.token[1], command.inspect_item,
                )
            except ValueError:
                valid = False
            if not valid or not self.game_is_foreground():
                return
        if command.final_bid:
            assert self.reader is not None
            _, frame = controller.screenshot()
            try:
                live = self.reader.read_final_submission(frame) if frame is not None and self.game_is_foreground() else None
            except ValueError:
                live = None
            if not live or not command.final_bid.matches(live) or not self.game_is_foreground():
                self.journal.write('click', {'name': command.name, 'token': command.token, 'sent': False,
                                             'reason': '终拍报价、余额或按钮状态需要重读'})
                return
        point_to_click = command.point
        if command.early_dialog:
            assert self.reader is not None
            button, payment = command.early_dialog
            _, frame = controller.screenshot()
            try:
                live = self.reader.read_early_confirm(frame) if frame is not None and self.game_is_foreground() else None
            except ValueError:
                live = None
            fresh_point = live.get(button) if live and (payment is None or payment == live.get('payment')) else None
            if not fresh_point or not self.game_is_foreground():
                self.journal.write('click', {'name': command.name, 'token': command.token, 'sent': False,
                                             'reason': '抢拍弹窗已变化，等待重新识别'})
                return
            point_to_click = fresh_point
        x, y = point_to_click
        point = Point(x - 1, y - 31)
        success = True
        if command.drag_from:
            sx, sy = command.drag_from
            controller.drag_to(point, start=Point(sx - 1, sy - 31), duration=0.35)
        else:
            success = controller.click(point, press_time=0.07)
        event = {'name': command.name, 'point': point_to_click, 'token': command.token, 'sent': bool(success)}
        if command.final_bid:
            event['amount'] = command.final_bid.value
        self.journal.write('click', event)
        if success:
            assert self.cycle is not None
            self.cycle.sent(command, now)
            auction_log(f'{command.name} {command.final_bid.value:,}' if command.final_bid else command.name)

    def game_is_foreground(self) -> bool:
        controller = self.ctx.controller
        return bool(controller.is_game_window_ready and win32gui.GetForegroundWindow() == controller.game_win.get_hwnd())

    def wait_for_game(self) -> OperationRoundResult:
        if not self.waiting_for_game:
            self.waiting_for_game = True
            self.hud_action_text = '等待游戏窗口'
            self.stage_key = self.active_signature = self.model_signature = self.status_signature = self.sent_signature = None
            self.generation += 1
            self.status_text = '切回《绝区零》后继续拍卖。'
            auction_log(self.status_text)
        return self.round_wait(wait_round_time=0.7)

    def poll_model(self, snapshot: dict[str, Any], start: float) -> None:
        if not self.key or self.pool is None:
            return
        if self.future and self.future.done():
            try:
                raw = self.future.result()
                if self.sent_generation == self.generation and self.sent_id and (snapshot.get('seconds_left') or 0) >= 4:
                    checked = checked_advice(raw, self.sent_id, snapshot)
                    if checked:
                        self.model_advice = checked
            except ModelError as exc:
                auction_log(f'{exc}，继续使用本地建议。', source='DeepSeek')
                if str(exc) in {'DeepSeek HTTP 401', 'DeepSeek HTTP 402', 'DeepSeek HTTP 403'}:
                    self.key = None
            finally:
                self.future = None
        seconds = snapshot.get('seconds_left') or 0
        if (not self.key or self.future is not None or seconds - (monotonic() - start) < 7
                or snapshot['phase'] not in LIVE_PHASES or self.sent_signature == self.model_signature
                or monotonic() - self.last_query_at < 3 or not SPENDING.intersection(snapshot['allowed_actions'])):
            return
        self.sent_generation = self.generation
        self.sent_id, self.sent_signature = snapshot['request_id'], self.model_signature
        self.last_query_at = monotonic()
        self.query_started = self.last_query_at
        self.future = self.pool.submit(request_advice, snapshot, self.key, self.system_prompt)

    def publish(self, advice: dict[str, Any], source: str) -> bool:
        message = display_text(advice)
        signature = (advice['phase'], message)
        if signature == self.status_signature:
            return False
        self.status_signature = signature
        self.status_text = message
        if advice.get('action') not in {'WAIT', 'CONTINUE'}:
            auction_log(message, source=source)
        return True

    def after_operation_done(self, result: OperationResult) -> None:
        if self.valuation_overlay is not None:
            self.valuation_overlay.updated.emit(False, None, None)
        self.stop_model()
        super().after_operation_done(result)

    def stop_model(self) -> None:
        if self.pool:
            self.pool.shutdown(wait=False, cancel_futures=True)
        self.pool = self.future = None
        self.key = None

    def handle_resume(self) -> None:
        self.active_signature = None
        self.model_signature = None
        self.stage_key = None
