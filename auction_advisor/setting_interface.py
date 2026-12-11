from __future__ import annotations

from functools import partial
from typing import TYPE_CHECKING, Any

import yaml
from PySide6.QtWidgets import QHBoxLayout, QLayout, QWidget
from qfluentwidgets import (BodyLabel, ComboBox, FluentIcon, InfoBar, PrimaryPushButton,
                            PushButton, SettingCard, SimpleCardWidget, SpinBox, SubtitleLabel)
from one_dragon.base.config.config_item import ConfigItem
from one_dragon_qt.widgets.column import Column
from one_dragon_qt.widgets.setting_card.combo_box_setting_card import ComboBoxSettingCard
from one_dragon_qt.widgets.setting_card.spin_box_setting_card import SpinBoxSettingCard
from one_dragon_qt.widgets.setting_card.switch_setting_card import SwitchSettingCard
from one_dragon_qt.widgets.setting_card.text_setting_card import TextSettingCard
from one_dragon_qt.widgets.vertical_scroll_interface import VerticalScrollInterface

from .const import APP_ID
from .reader import SKILLS, VENUES
from .settings import (
    DECISION_MODES,
    DEFAULTS,
    FINAL_BID_STRATEGIES,
    decision_mode_for,
    match_reject_rules,
    read_settings,
    save_setting,
)
from .ui_text import ui

if TYPE_CHECKING:
    from zzz_od.context.zzz_context import ZContext


class AuctionSettingInterface(VerticalScrollInterface):
    def __init__(self, ctx: ZContext, parent: QWidget | None = None) -> None:
        self.path = ctx.get_plugin_data_dir(APP_ID) / 'settings.yml'
        super().__init__(None, 'auction_advisor_setting', ui('拍卖大亨设置'), FluentIcon.SETTING, parent)

    def get_content_widget(self) -> QWidget:
        content = Column()
        content.v_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        try:
            settings = DEFAULTS | read_settings(self.path)
            decision_mode = decision_mode_for(settings)
        except (OSError, ValueError, yaml.YAMLError):
            settings = DEFAULTS
            decision_mode = decision_mode_for(settings)

        self._decision_mode: str = decision_mode
        self._clue_cap_cards: list[TextSettingCard] = []

        # 1. 基础与匹配
        basic_group = self._section(content, '基础与匹配')
        enabled = SwitchSettingCard(icon=FluentIcon.PLAY, title=ui('自动操作'), content=ui('开启后会自动点击游戏控件，关闭后只给建议。'))
        enabled.setValue(settings['automatic'] is True, emit_signal=False)
        enabled.value_changed.connect(partial(self._save, 'automatic'))
        basic_group.add_widget(enabled)
        self._add_combo(basic_group, 'character', '使用角色', '自动模式推荐叶瞬光。',
                        [('自动（推荐叶瞬光）', 'auto'), *((name, name) for name in SKILLS)], settings['character'])
        self._add_combo(basic_group, 'venue', '拍卖场次', '跟随当前高亮卡，也可以指定一个场次。',
                        [('跟随大厅', 'follow'), *((name, name) for name in VENUES)], settings['venue'])
        for key, title, description in (
            ('keep_diamond_loot', '中拍后保留珍贵物品', '在带出界面选中带钻石角标的物品。'),
            ('keep_keycard_loot', '中拍后保留房卡', '在带出界面选中带门禁卡角标的物品。'),
        ):
            card = SwitchSettingCard(icon=FluentIcon.ACCEPT, title=ui(title), content=ui(description))
            card.setValue(settings[key] is True, emit_signal=False)
            card.value_changed.connect(partial(self._save, key))
            basic_group.add_widget(card)

        rules_group = self._section(content, '匹配拒绝条件')
        toolbar = SettingCard(
            FluentIcon.PEOPLE, ui('按角色人数拒绝匹配'),
            ui('统计四个席位（含自己）。任一条件满足就拒绝并重新匹配。'),
        )
        add_rule = PrimaryPushButton(ui('添加条件'), toolbar)
        toolbar.hBoxLayout.addWidget(add_rule)
        toolbar.hBoxLayout.addSpacing(16)
        rules_group.add_widget(toolbar)
        self._rules_list = Column(spacing=2)
        self._rules_list.hide()
        content.add_widget(self._rules_list)
        self._rule_rows: list[tuple[SimpleCardWidget, ComboBox, SpinBox]] = []
        try:
            rules = match_reject_rules(settings.get('match_reject_rules', []))
        except ValueError:
            rules = []
        for rule in rules:
            self._add_rule_row(rule['character'], rule['minimum'])
        add_rule.clicked.connect(self._add_rule)

        # 2. 决策引擎
        decision_group = self._section(content, '决策引擎')
        self._add_combo(
            decision_group,
            'decision_mode',
            '决策模式',
            '混合模型使用离线策略购买、竞拍线索和终拍。躺平跳过买卡与出价。重新启动拍卖助手后生效。',
            [(label, mode) for mode, label in DECISION_MODES.items()],
            decision_mode,
        )

        # 3. 线索阶段（第 1～4 回合）
        clue_group = self._section(content, '线索阶段（第 1～4 回合）')
        raw_venue_caps = settings.get('max_clue_bids')
        venue_caps = raw_venue_caps if isinstance(raw_venue_caps, dict) else {}
        for venue, placeholder in (('大众场', '2000'), ('新贵场', '8000'), ('富豪场', '20000')):
            self._add_max_clue_bid_input(clue_group, venue, venue_caps.get(venue), placeholder)

        # 4. 终拍出价
        final_group = self._section(content, '终拍阶段')
        self._final_strategy_card = self._add_combo(
            final_group,
            'final_bid_strategy',
            '终拍出价策略',
            '逐步加价从最低合法价起报。上限一口价直报上限。RL 动态博弈按离线模型选择出价时机和金额。',
            [(label, strat) for strat, label in FINAL_BID_STRATEGIES.items()],
            settings.get('final_bid_strategy', 'gradual'),
        )

        # 5. 运行终止条件
        stop_group = self._section(content, '运行终止条件')
        matches = SpinBoxSettingCard(
            icon=FluentIcon.HISTORY,
            title=ui('自动对局数'),
            content=ui('只统计已结算的对局。0 表示持续运行，直到手动停止。'),
            minimum=0,
            maximum=999999,
        )
        matches.setValue(settings['matches'] if type(settings['matches']) is int else 1, emit_signal=False)
        matches.value_changed.connect(partial(self._save, 'matches'))
        stop_group.add_widget(matches)
        self._add_max_total_loss_input(stop_group, settings.get('max_total_loss', 0))

        content.add_stretch(1)
        self._sync_all_states()
        return content

    @staticmethod
    def _section(content: Column, title: str) -> Column:
        group = Column(spacing=3)
        group.v_layout.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        group.add_widget(SubtitleLabel(ui(title)))
        group.v_layout.addSpacing(9)
        content.add_widget(group)
        return group

    def _add_rule_row(self, character: str, minimum: int) -> None:
        row = SimpleCardWidget()
        layout = QHBoxLayout(row)
        layout.setContentsMargins(16, 8, 16, 8)
        characters = ComboBox(row)
        characters.setMinimumWidth(130)
        characters.setAccessibleName(ui('角色'))
        for name in SKILLS:
            characters.addItem(ui(name), userData=name)
        characters.setCurrentIndex(tuple(SKILLS).index(character))
        count = SpinBox(row)
        count.setFixedWidth(95)
        count.setAccessibleName(ui('最低人数'))
        count.setRange(1, 4)
        count.setValue(minimum)
        remove = PushButton(ui('删除条件'), row)
        layout.addWidget(characters)
        layout.addWidget(BodyLabel(ui('人数 ≥'), row))
        layout.addWidget(count)
        layout.addStretch()
        layout.addWidget(remove)
        self._rules_list.add_widget(row)
        self._rules_list.show()
        rule = (row, characters, count)
        self._rule_rows.append(rule)
        characters.currentIndexChanged.connect(self._save_rules)
        count.valueChanged.connect(self._save_rules)
        remove.clicked.connect(partial(self._remove_rule, rule))

    def _add_rule(self) -> None:
        self._add_rule_row(next(iter(SKILLS)), 1)
        self._save_rules()

    def _remove_rule(self, rule: tuple[SimpleCardWidget, ComboBox, SpinBox]) -> None:
        index = self._rule_rows.index(rule)
        self._rule_rows.pop(index)
        if self._save_rules():
            self._rules_list.remove_widget(rule[0])
            rule[0].hide()
            rule[0].deleteLater()
            self._rules_list.setVisible(bool(self._rule_rows))
        else:
            self._rule_rows.insert(index, rule)

    def _save_rules(self) -> bool:
        return self._save('match_reject_rules', [
            {'character': characters.currentData(), 'minimum': count.value()}
            for _, characters, count in self._rule_rows
        ])

    def _sync_all_states(self) -> None:
        can_bid = self._decision_mode == 'hybrid_rl'
        for card in self._clue_cap_cards:
            card.setEnabled(can_bid)
        self._final_strategy_card.setEnabled(can_bid)

    def _add_max_clue_bid_input(self, group: Column, venue: str, value: Any, placeholder: str) -> None:
        card = TextSettingCard(
            icon=FluentIcon.SETTING,
            title=ui('{venue} · 单条线索出价上限').format(venue=ui(venue)),
            content=ui('混合模型购买或竞拍单条线索的硬上限。留空按模型计算，填 0 仅免费。'),
            input_placeholder=ui('留空按模型计算，例如 {amount}').format(amount=placeholder),
        )
        card.setValue(str(value) if type(value) is int and value >= 0 else '', emit_signal=False)
        button = PrimaryPushButton(ui('保存'))
        card.hBoxLayout.addWidget(button)
        card.hBoxLayout.addSpacing(16)
        button.clicked.connect(partial(self._save_max_clue_bid, venue, card))
        card.line_edit.returnPressed.connect(button.click)
        self._clue_cap_cards.append(card)
        group.add_widget(card)

    def _save_max_clue_bid(self, venue: str, card: TextSettingCard) -> None:
        raw = card.getValue().strip().replace(',', '').replace('，', '')
        if not raw:
            value: int | None = None
        else:
            if not raw.isdigit():
                InfoBar.error(ui('上限无效'), ui('请输入非负整数（如 8000），或留空表示不设硬上限。'), parent=self)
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
            InfoBar.error(ui('保存失败'), ui('拍卖助手设置文件无法写入。'), parent=self)
            return
        if value is None:
            card.setValue('', emit_signal=False)
            InfoBar.success(ui('已保存'), ui('{venue}的单条线索出价上限已清除。重新启动拍卖助手后生效。').format(venue=ui(venue)), parent=self)
        else:
            card.setValue(str(value), emit_signal=False)
            InfoBar.success(ui('已保存'), ui('{venue}的单条线索出价上限为 {amount:,}。重新启动拍卖助手后生效。').format(venue=ui(venue), amount=value), parent=self)

    def _add_max_total_loss_input(self, group: Column, value: Any) -> None:
        card = TextSettingCard(
            icon=FluentIcon.CLOSE,
            title=ui('累计最大亏损量'),
            content=ui('本次运行累计个人净亏损大于等于该数值时，返回大厅后自动停止。留空或填 0 表示不限制。'),
            input_placeholder=ui('0 或留空表示不限，例如 2000000'),
        )
        card.setValue(str(value) if type(value) is int and value > 0 else '', emit_signal=False)
        button = PrimaryPushButton(ui('保存'))
        card.hBoxLayout.addWidget(button)
        card.hBoxLayout.addSpacing(16)
        button.clicked.connect(partial(self._save_max_total_loss, card))
        card.line_edit.returnPressed.connect(button.click)
        group.add_widget(card)

    def _save_max_total_loss(self, card: TextSettingCard) -> None:
        raw = card.getValue().strip().replace(',', '').replace('，', '')
        if not raw:
            value = 0
        else:
            if not raw.isdigit():
                InfoBar.error(ui('上限无效'), ui('请输入非负整数（如 2000000），0 或留空表示不限制。'), parent=self)
                return
            value = int(raw)
        try:
            save_setting(self.path, 'max_total_loss', value)
        except (OSError, ValueError, yaml.YAMLError):
            InfoBar.error(ui('保存失败'), ui('拍卖助手设置文件无法写入。'), parent=self)
            return
        if value == 0:
            card.setValue('', emit_signal=False)
            InfoBar.success(ui('已保存'), ui('累计最大亏损量已清除（不限制）。重新启动拍卖助手后生效。'), parent=self)
        else:
            card.setValue(str(value), emit_signal=False)
            InfoBar.success(ui('已保存'), ui('累计最大亏损量设为 {amount:,}。重新启动拍卖助手后生效。').format(amount=value), parent=self)

    def _add_combo(
        self,
        group: Column,
        name: str,
        title: str,
        text: str,
        options: list[tuple[str, str | bool]],
        value: str | bool,
    ) -> ComboBoxSettingCard:
        card = ComboBoxSettingCard(
            icon=FluentIcon.SETTING,
            title=ui(title),
            content=ui(text),
            options_list=[ConfigItem(ui(label), data) for label, data in options],
        )
        card.setValue(value, emit_signal=False)
        card.value_changed.connect(lambda _index, selected: self._save(name, selected))
        group.add_widget(card)
        return card

    def _save(self, key: str, value: Any) -> bool:
        try:
            save_setting(self.path, key, value)
        except (OSError, ValueError, yaml.YAMLError):
            InfoBar.error(ui('保存失败'), ui('拍卖助手设置文件无法写入。'), parent=self)
            return False
        if key == 'decision_mode':
            self._decision_mode = str(value)
            self._sync_all_states()
        return True
