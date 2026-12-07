from __future__ import annotations

import math
import os
from decimal import Decimal, InvalidOperation
from functools import partial
from typing import TYPE_CHECKING, Any

import yaml
from PySide6.QtWidgets import QWidget
from qfluentwidgets import FluentIcon, InfoBar, PrimaryPushButton, SettingCardGroup
from one_dragon.base.config.config_item import ConfigItem
from one_dragon_qt.widgets.column import Column
from one_dragon_qt.widgets.setting_card.combo_box_setting_card import ComboBoxSettingCard
from one_dragon_qt.widgets.setting_card.spin_box_setting_card import SpinBoxSettingCard
from one_dragon_qt.widgets.setting_card.switch_setting_card import SwitchSettingCard
from one_dragon_qt.widgets.setting_card.text_setting_card import TextSettingCard
from one_dragon_qt.widgets.vertical_scroll_interface import VerticalScrollInterface

from .const import APP_ID
from .deepseek import key_path, save_key
from .reader import SKILLS, VENUES
from .settings import (
    DECISION_MODES,
    DEFAULTS,
    FINAL_BID_STRATEGIES,
    VALUATION_SOURCES,
    decision_mode_for,
    read_settings,
    save_setting,
)

if TYPE_CHECKING:
    from zzz_od.context.zzz_context import ZContext


class AuctionSettingInterface(VerticalScrollInterface):
    def __init__(self, ctx: ZContext, parent: QWidget | None = None) -> None:
        self.path = ctx.get_plugin_data_dir(APP_ID) / 'settings.yml'
        super().__init__(None, 'auction_advisor_setting', '拍卖大亨设置', FluentIcon.SETTING, parent)

    def get_content_widget(self) -> QWidget:
        content = Column()
        try:
            settings = DEFAULTS | read_settings(self.path)
            decision_mode = decision_mode_for(settings)
        except (OSError, ValueError, yaml.YAMLError):
            settings = DEFAULTS
            decision_mode = decision_mode_for(settings)

        self._decision_mode: str = decision_mode
        self._valuation_source: str = str(settings.get('valuation_source', 'mixed'))
        self._clue_cap_cards: list[tuple[str, TextSettingCard, PrimaryPushButton]] = []

        # 1. 基础与匹配
        basic_group = SettingCardGroup('基础与匹配')
        content.add_widget(basic_group)
        enabled = SwitchSettingCard(icon=FluentIcon.PLAY, title='自动操作', content='开启后会自动点击游戏控件，关闭后只给建议。')
        enabled.setValue(settings['automatic'] is True, emit_signal=False)
        enabled.value_changed.connect(partial(self._save, 'automatic'))
        basic_group.addSettingCard(enabled)
        self._add_combo(basic_group, 'character', '使用角色', '自动模式推荐叶瞬光。',
                        [('自动（推荐叶瞬光）', 'auto'), *((name, name) for name in SKILLS)], settings['character'])
        self._add_combo(basic_group, 'venue', '拍卖场次', '跟随当前高亮卡，也可以指定一个场次。',
                        [('跟随大厅', 'follow'), *((name, name) for name in VENUES)], settings['venue'])
        keep_loot = SwitchSettingCard(
            icon=FluentIcon.ACCEPT,
            title='中拍后保留珍贵物品（钻石角标）',
            content='开启后在带出界面自动选中白色钻石角标藏品放入仓库；关闭后直接跳过选中，全部折现为丁尼。',
        )
        keep_loot.setValue(settings.get('keep_diamond_loot', True) is True, emit_signal=False)
        keep_loot.value_changed.connect(partial(self._save, 'keep_diamond_loot'))
        basic_group.addSettingCard(keep_loot)

        # 2. 决策引擎
        decision_group = SettingCardGroup('决策引擎')
        content.add_widget(decision_group)
        self._add_combo(
            decision_group,
            'decision_mode',
            '决策模式',
            '纯算法走手工规则；混合模型（全链路 RL）联合使用离线训练的买/拍线索与终拍模型；躺平跳过买卡与出价。重启后生效。',
            [(label, mode) for mode, label in DECISION_MODES.items()],
            decision_mode,
        )
        self._add_key_input(decision_group)

        # 3. 线索阶段（第 1～4 回合）
        clue_group = SettingCardGroup('线索阶段（第 1～4 回合）')
        content.add_widget(clue_group)
        raw_venue_caps = settings.get('max_clue_bids')
        venue_caps = raw_venue_caps if isinstance(raw_venue_caps, dict) else {}
        for venue, placeholder in (('大众场', '2000'), ('新贵场', '8000'), ('富豪场', '20000')):
            self._add_max_clue_bid_input(clue_group, venue, venue_caps.get(venue), placeholder)

        # 4. 终拍阶段（估值与 5 次出价策略）
        final_group = SettingCardGroup('终拍阶段（估值与出价策略）')
        content.add_widget(final_group)
        self._val_source_card = self._add_combo(
            final_group,
            'valuation_source',
            '出价估值依据',
            '综合优先用可覆盖全仓的独立估值。独立估值可使用局部盘面估算。',
            [(label, source) for source, label in VALUATION_SOURCES.items()],
            self._valuation_source,
        )
        ratio = settings.get('valuation_ratio', 50.0)
        if type(ratio) in (int, float) and math.isfinite(ratio):
            ratio = min(100.0, max(0.0, ratio))
        else:
            ratio = 50.0
        self._add_ratio_input(final_group, ratio)
        self._final_strategy_card = self._add_combo(
            final_group,
            'final_bid_strategy',
            '终拍出价策略',
            '逐步加价从最低合法价起报；上限一口价直报上限；RL 动态博弈按离线 Step 5 模型动态控制时机、诱敌抬价与终盘跳价封顶。',
            [(label, strat) for strat, label in FINAL_BID_STRATEGIES.items()],
            settings.get('final_bid_strategy', 'gradual'),
        )

        # 5. 运行终止条件
        stop_group = SettingCardGroup('运行终止条件')
        content.add_widget(stop_group)
        matches = SpinBoxSettingCard(
            icon=FluentIcon.HISTORY,
            title='自动对局数',
            content='只统计已结算的对局。0 表示持续运行，直到手动停止。',
            minimum=0,
            maximum=999999,
        )
        matches.setValue(settings['matches'] if type(settings['matches']) is int else 1, emit_signal=False)
        matches.value_changed.connect(partial(self._save, 'matches'))
        stop_group.addSettingCard(matches)
        self._add_max_total_loss_input(stop_group, settings.get('max_total_loss', 0))

        self._sync_all_states()
        return content

    def _sync_all_states(self) -> None:
        mode = self._decision_mode
        val_src = self._valuation_source
        is_lie_flat = mode == 'lie_flat'
        is_hybrid_rl = mode == 'hybrid_rl'

        # DeepSeek API Key 仅在 DeepSeek 模式可用
        key_card = getattr(self, '_key_card', None)
        key_btn = getattr(self, '_key_button', None)
        if key_card is not None:
            key_enabled = mode == 'deepseek'
            key_card.setEnabled(key_enabled)
            if key_btn is not None:
                key_btn.setEnabled(key_enabled and bool(key_card.getValue().strip()))
            if hasattr(key_card, 'setContent'):
                key_card.setContent(
                    getattr(self, '_key_default_detail', '密钥由 Windows 为当前用户加密存储。')
                    if key_enabled else
                    '当前未选择「DeepSeek 参与」，无需配置 API Key，此项已禁用。'
                )

        # 线索阶段：躺平禁用；全链路 RL 提示作为硬天花板保护
        for venue, card, button in getattr(self, '_clue_cap_cards', []):
            card.setEnabled(not is_lie_flat)
            button.setEnabled(not is_lie_flat)
            if hasattr(card, 'setContent'):
                if is_lie_flat:
                    card.setContent('当前为「躺平」模式，跳过买卡与线索竞拍，此项已禁用。')
                elif is_hybrid_rl:
                    card.setContent(f'{venue}单条线索硬天花板上限（作为全链路 RL 线索模型的最高保护上限）。留空按 RL 模型计算；填 0 仅免费。')
                else:
                    card.setContent(f'{venue}单条线索购买或竞拍的最高硬币上限。留空不设硬上限（按默认倍数计算）；填 0 表示仅免费线索。')

        # 终拍阶段：出价估值依据
        val_card = getattr(self, '_val_source_card', None)
        if val_card is not None:
            val_enabled = not is_lie_flat and not is_hybrid_rl
            val_card.setEnabled(val_enabled)
            if hasattr(val_card, 'setContent'):
                if is_lie_flat:
                    val_card.setContent('当前为「躺平」模式，跳过终拍出价，此项已禁用。')
                elif is_hybrid_rl:
                    val_card.setContent('当前已选「混合模型（全链路 RL）」，终拍估值已由离线混合模型自动接管，此项已禁用。')
                else:
                    val_card.setContent('综合优先用可覆盖全仓的独立估值。独立估值可使用局部盘面估算。')

        # 终拍阶段：估值区间比例
        ratio_card = getattr(self, '_ratio_card', None)
        ratio_btn = getattr(self, '_ratio_button', None)
        if ratio_card is not None:
            ratio_enabled = not is_lie_flat and not is_hybrid_rl and val_src != 'hybrid'
            ratio_card.setEnabled(ratio_enabled)
            if ratio_btn is not None:
                ratio_btn.setEnabled(ratio_enabled)
            if hasattr(ratio_card, 'setContent'):
                if is_lie_flat:
                    ratio_card.setContent('当前为「躺平」模式，跳过终拍出价，此项已禁用。')
                elif is_hybrid_rl:
                    ratio_card.setContent('当前已选「混合模型（全链路 RL）」，预算由模型内置自适应 β 自动计算，此项已禁用。')
                elif val_src == 'hybrid':
                    ratio_card.setContent('当前已选「混合模型（离线策略）」，预算由模型内置自适应 β 自动计算，此项已禁用。')
                else:
                    ratio_card.setContent('在所用区间内按比例取预算基准。图鉴估值时，0 取最低值，100 取去高价后的均值。')

        # 终拍阶段：终拍出价策略（仅躺平禁用；全链路 RL 允许自由切换逐步加价 / Step 5 动态博弈）
        strat_card = getattr(self, '_final_strategy_card', None)
        if strat_card is not None:
            strat_card.setEnabled(not is_lie_flat)
            if hasattr(strat_card, 'setContent'):
                strat_card.setContent(
                    '当前为「躺平」模式，跳过终拍出价，此项已禁用。'
                    if is_lie_flat else
                    '逐步加价从最低合法价起报；上限一口价直报上限；RL 动态博弈按离线 Step 5 模型动态控制时机、诱敌抬价与终盘跳价封顶。'
                )

    def _add_ratio_input(self, group: SettingCardGroup, value: Any) -> None:
        card = TextSettingCard(
            icon=FluentIcon.SETTING,
            title='估值区间比例（%）',
            content='在所用区间内按比例取预算基准。图鉴估值时，0 取最低值，100 取去高价后的均值。',
            input_placeholder='0～100，例如 50 或 72.5',
        )
        card.setValue(str(value), emit_signal=False)
        button = PrimaryPushButton('保存')
        card.hBoxLayout.addWidget(button)
        card.hBoxLayout.addSpacing(16)
        button.clicked.connect(partial(self._save_ratio, card))
        card.line_edit.returnPressed.connect(button.click)
        self._ratio_card = card
        self._ratio_button = button
        group.addSettingCard(card)

    def _save_ratio(self, card: TextSettingCard) -> None:
        raw = card.getValue().strip()
        try:
            ratio = Decimal(raw)
            if not ratio.is_finite() or ratio < 0 or ratio > 100:
                raise InvalidOperation
            value = float(ratio)
            if not math.isfinite(value):
                raise InvalidOperation
        except (InvalidOperation, ValueError, OverflowError):
            InfoBar.error('比例无效', '请输入 0 到 100 之间的百分数，例如 50 或 72.5。', parent=self)
            return
        try:
            save_setting(self.path, 'valuation_ratio', value)
        except (OSError, ValueError, yaml.YAMLError):
            InfoBar.error('保存失败', '拍卖助手设置文件无法写入。', parent=self)
            return
        InfoBar.success('已保存', f'参考估值区间比例设为 {value:g}%。重新启动拍卖助手后生效。', parent=self)

    def _add_max_clue_bid_input(self, group: SettingCardGroup, venue: str, value: Any, placeholder: str) -> None:
        card = TextSettingCard(
            icon=FluentIcon.SETTING,
            title=f'{venue} · 单条线索出价上限',
            content=f'{venue}单条线索购买或竞拍的最高硬币上限。留空不设硬上限（按默认倍数计算）；填 0 表示仅免费线索。',
            input_placeholder=f'留空不限，例如 {placeholder}',
        )
        card.setValue(str(value) if type(value) is int and value >= 0 else '', emit_signal=False)
        button = PrimaryPushButton('保存')
        card.hBoxLayout.addWidget(button)
        card.hBoxLayout.addSpacing(16)
        button.clicked.connect(partial(self._save_max_clue_bid, venue, card))
        card.line_edit.returnPressed.connect(button.click)
        self._clue_cap_cards.append((venue, card, button))
        group.addSettingCard(card)

    def _save_max_clue_bid(self, venue: str, card: TextSettingCard) -> None:
        raw = card.getValue().strip().replace(',', '').replace('，', '')
        if not raw:
            value: int | None = None
        else:
            if not raw.isdigit():
                InfoBar.error('上限无效', '请输入非负整数（如 8000），或留空表示不设硬上限。', parent=self)
                return
            value = int(raw)
        try:
            current = read_settings(self.path).get('max_clue_bids')
            venue_caps = dict(current) if isinstance(current, dict) else {}
            if value is None:
                venue_caps.pop(venue, None)
            else:
                venue_caps[venue] = value
            save_setting(self.path, 'max_clue_bids', venue_caps)
        except (OSError, ValueError, yaml.YAMLError):
            InfoBar.error('保存失败', '拍卖助手设置文件无法写入。', parent=self)
            return
        if value is None:
            card.setValue('', emit_signal=False)
            InfoBar.success('已保存', f'{venue}单条线索出价上限已清除（不设硬上限）。重新启动拍卖助手后生效。', parent=self)
        else:
            card.setValue(str(value), emit_signal=False)
            InfoBar.success('已保存', f'{venue}单条线索出价上限设为 {value:,}。重新启动拍卖助手后生效。', parent=self)

    def _add_max_total_loss_input(self, group: SettingCardGroup, value: Any) -> None:
        card = TextSettingCard(
            icon=FluentIcon.CLOSE,
            title='累计最大亏损量',
            content='本次运行累计个人净亏损大于等于该数值时，返回大厅后自动停止。留空或填 0 表示不限制。',
            input_placeholder='0 或留空表示不限，例如 2000000',
        )
        card.setValue(str(value) if type(value) is int and value > 0 else '', emit_signal=False)
        button = PrimaryPushButton('保存')
        card.hBoxLayout.addWidget(button)
        card.hBoxLayout.addSpacing(16)
        button.clicked.connect(partial(self._save_max_total_loss, card))
        card.line_edit.returnPressed.connect(button.click)
        group.addSettingCard(card)

    def _save_max_total_loss(self, card: TextSettingCard) -> None:
        raw = card.getValue().strip().replace(',', '').replace('，', '')
        if not raw:
            value = 0
        else:
            if not raw.isdigit():
                InfoBar.error('上限无效', '请输入非负整数（如 2000000），0 或留空表示不限制。', parent=self)
                return
            value = int(raw)
        try:
            save_setting(self.path, 'max_total_loss', value)
        except (OSError, ValueError, yaml.YAMLError):
            InfoBar.error('保存失败', '拍卖助手设置文件无法写入。', parent=self)
            return
        if value == 0:
            card.setValue('', emit_signal=False)
            InfoBar.success('已保存', '累计最大亏损量已清除（不限制）。重新启动拍卖助手后生效。', parent=self)
        else:
            card.setValue(str(value), emit_signal=False)
            InfoBar.success('已保存', f'累计最大亏损量设为 {value:,}。重新启动拍卖助手后生效。', parent=self)

    def _add_combo(
        self,
        group: SettingCardGroup,
        name: str,
        title: str,
        text: str,
        options: list[tuple[str, str | bool]],
        value: str | bool,
    ) -> ComboBoxSettingCard:
        card = ComboBoxSettingCard(
            icon=FluentIcon.SETTING,
            title=title,
            content=text,
            options_list=[ConfigItem(label, data) for label, data in options],
        )
        card.setValue(value, emit_signal=False)
        card.value_changed.connect(lambda _index, selected: self._save(name, selected))
        group.addSettingCard(card)
        return card

    def _add_key_input(self, group: SettingCardGroup) -> None:
        path = key_path()
        is_saved = path is not None and path.is_file()
        hint = '已保存，输入新 Key 可替换' if is_saved else '输入 DeepSeek API Key'
        detail = '密钥由 Windows 为当前用户加密存储。'
        if os.environ.get('DEEPSEEK_API_KEY', '').strip():
            detail = '已启用环境变量 DEEPSEEK_API_KEY，运行时优先使用该值。'
        card = TextSettingCard(
            icon=FluentIcon.SETTING,
            title='DeepSeek API Key',
            content=detail,
            input_placeholder=hint,
            is_password=True,
        )
        card.toggle_button.hide()
        button = PrimaryPushButton('保存')
        button.setEnabled(False)
        card.hBoxLayout.addWidget(button)
        card.hBoxLayout.addSpacing(16)
        card.line_edit.textChanged.connect(
            lambda value: button.setEnabled(card.isEnabled() and bool(value.strip()))
        )
        button.clicked.connect(partial(self._save_api_key, card))
        card.line_edit.returnPressed.connect(button.click)
        self._key_card = card
        self._key_button = button
        self._key_default_detail = detail
        group.addSettingCard(card)

    def _save_api_key(self, card: TextSettingCard) -> None:
        try:
            save_key(card.getValue())
        except ValueError:
            InfoBar.error('无法保存', '请检查 Key 是否完整，且只有一行。', parent=self)
            return
        except OSError:
            InfoBar.error('无法保存', 'Windows 无法加密或写入该 Key。', parent=self)
            return
        card.line_edit.clear()
        card.line_edit.setPlaceholderText('已保存，输入新 Key 可替换')
        InfoBar.success('已保存', '重新启动拍卖助手后生效。', parent=self)

    def _save(self, key: str, value: Any) -> None:
        try:
            save_setting(self.path, key, value)
        except (OSError, ValueError, yaml.YAMLError):
            InfoBar.error('保存失败', '拍卖助手设置文件无法写入。', parent=self)
            return
        if key == 'valuation_source':
            self._valuation_source = str(value)
            self._sync_all_states()
        elif key == 'decision_mode':
            self._decision_mode = str(value)
            self._sync_all_states()
