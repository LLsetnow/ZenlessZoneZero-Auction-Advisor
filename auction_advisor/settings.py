from __future__ import annotations

from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import yaml

from .reader import SKILLS, VENUES


LIMITS: dict[str, int | None] = {'max_clue_bid': None, 'max_final_bid': None, 'min_profit': 0, 'risk_reserve': 50000}
DEFAULTS = {
    'matches': 0,
    'max_total_loss': 4_000_000,
    'character': 'auto',
    'venue': '富豪场',
    'final_bid_strategy': 'dynamic_rl',
    'automatic': True,
    'keep_diamond_loot': False,
    'keep_keycard_loot': False,
    'decision_mode': 'hybrid_rl',
}
DECISION_MODES = {'lie_flat': '躺平', 'hybrid_rl': '混合模型（全链路 RL）'}
FINAL_BID_STRATEGIES = {'gradual': '逐步加价', 'one_shot': '上限一口价', 'dynamic_rl': 'RL 动态博弈（Step 5）'}


def decision_mode_for(data: dict[str, Any]) -> str:
    mode = data.get('decision_mode', DEFAULTS['decision_mode'])
    if mode in ('local', 'deepseek'):
        return DEFAULTS['decision_mode']
    if not isinstance(mode, str) or mode not in DECISION_MODES:
        raise ValueError('决策模式设置无效')
    return mode


def match_reject_rules(value: Any) -> list[dict[str, Any]]:
    if not isinstance(value, list) or any(
        not isinstance(rule, dict) or not isinstance(rule.get('character'), str) or rule['character'] not in SKILLS
        or type(rule.get('minimum')) is not int or not 1 <= rule['minimum'] <= 4
        for rule in value
    ):
        raise ValueError('匹配拒绝条件需要有效角色和 1～4 的人数')
    return value


def read_settings(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding='utf-8-sig')) if path.is_file() else {}
    if data is None:
        return {}
    if not isinstance(data, dict):
        raise ValueError('设置文件应为键值配置')
    return data


def save_setting(path: Path, name: str, value: Any) -> None:
    data = read_settings(path)
    data[name] = value
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent, delete=False) as stream:
        tmp = Path(stream.name)
        yaml.safe_dump(data, stream, allow_unicode=True, sort_keys=False)
    try:
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def config_for(data_dir: Path) -> dict[str, Any]:
    data = read_settings(data_dir / 'settings.yml')
    decision_mode = decision_mode_for(data)
    options = DEFAULTS | {key: data[key] for key in DEFAULTS if key in data}
    if options.get('max_total_loss') is None:
        options['max_total_loss'] = 0
    if (type(options['matches']) is not int or not 0 <= options['matches'] <= 999999
            or type(options['max_total_loss']) is not int or options['max_total_loss'] < 0
            or options['character'] not in ('auto', *SKILLS) or options['venue'] not in ('follow', *VENUES)
            or options['final_bid_strategy'] not in tuple(FINAL_BID_STRATEGIES)
            or type(options['automatic']) is not bool
            or type(options['keep_diamond_loot']) is not bool
            or type(options['keep_keycard_loot']) is not bool):
        raise ValueError('对局数、角色、场次或策略设置无效')
    limits = LIMITS | {key: data[key] for key in LIMITS if key in data}
    if any((value is not None or key in {'min_profit', 'risk_reserve'}) and (type(value) is not int or value < 0)
           for key, value in limits.items()):
        raise ValueError('竞拍预算应为非负整数')
    raw_venue_caps = data.get('max_clue_bids') or {}
    if not isinstance(raw_venue_caps, dict) or any(
        venue not in VENUES or (cap is not None and (type(cap) is not int or cap < 0))
        for venue, cap in raw_venue_caps.items()
    ):
        raise ValueError('各场次单条线索出价上限应为非负整数')
    max_clue_bids = {venue: raw_venue_caps.get(venue) for venue in VENUES if raw_venue_caps.get(venue) is not None}
    limits = limits | {'max_clue_bids': max_clue_bids}
    opening = data.get('opening_bids', {})
    if not isinstance(opening, dict) or any(
        type(fee) is not int or fee < 0 or type(bid) is not int or bid <= 0 for fee, bid in opening.items()
    ):
        raise ValueError('起拍价设置无效')
    return options | {'limits': limits, 'max_clue_bids': max_clue_bids, 'opening_bids': opening,
                      'decision_mode': decision_mode,
                      'match_reject_rules': match_reject_rules(data.get('match_reject_rules', []))}
