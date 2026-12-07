#!/usr/bin/env python3
"""从拍卖大亨历史对局提取可追溯、可增量更新的线索卡清单。

用法:
    python scripts/extract_clue_catalog.py F:/ZenlessZoneZero-OneDragon/plugin_data/auction_advisor/matches
    python scripts/extract_clue_catalog.py <matches_dir> --output-dir docs --incremental
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import cv2
import numpy as np

SCHEMA_VERSION = 1

CATEGORIES_RAW = ('工业物资', '战术装备', '珠宝饰品', '音像文件', '收藏纪念', '服饰日用', '日用服饰')
CATEGORY_CANONICAL = {
    '工业物资': '工业物资',
    '战术装备': '战术装备',
    '珠宝饰品': '珠宝饰品',
    '音像文件': '音像文件',
    '收藏纪念': '收藏纪念',
    '服饰日用': '日用服饰',
    '日用服饰': '日用服饰',
}
CATEGORY_SLUG = {
    '工业物资': 'industrial',
    '战术装备': 'tactical',
    '珠宝饰品': 'jewelry',
    '音像文件': 'media',
    '收藏纪念': 'collectible',
    '日用服饰': 'apparel',
}
CATEGORY_DISPLAY_CARD = {
    '工业物资': '工业物资',
    '战术装备': '战术装备类',
    '珠宝饰品': '珠宝饰品类',
    '音像文件': '音像文件类',
    '收藏纪念': '收藏纪念类',
    '日用服饰': '服饰日用类',
}
QUALITY_ORDER = ('C', 'B', 'A', 'S', 'Z')
VENUES = ('大众场', '新贵场', '富豪场', '未知')
SLOT_OFFSETS = {1: 0, 2: 216, 3: 433}

# 已知线索效果属性的规范化映射
ATTR_PATTERNS: list[tuple[str, tuple[str, ...], str, str]] = [
    (r'轮廓[、,，I|]?\s*品质[和与及]品类', ('outline', 'quality', 'category'), 'outline_quality_category', '轮廓、品质和品类'),
    (r'品质[和与及]轮廓', ('outline', 'quality'), 'quality_outline', '品质和轮廓'),
    (r'轮廓[和与及]品质', ('outline', 'quality'), 'quality_outline', '品质和轮廓'),
    (r'轮廓[和与及]品类', ('outline', 'category'), 'outline_category', '轮廓和品类'),
    (r'品类[和与及]轮廓', ('outline', 'category'), 'outline_category', '轮廓和品类'),
    (r'品质[和与及]品类', ('quality', 'category'), 'quality_category', '品质和品类'),
    (r'品类[和与及]品质', ('quality', 'category'), 'quality_category', '品质和品类'),
    (r'完整信息', ('full_info',), 'full_info', '完整信息'),
    (r'轮廓', ('outline',), 'outline', '轮廓'),
    (r'品质', ('quality',), 'quality', '品质'),
    (r'品类', ('category',), 'category', '品类'),
]

EXTREME_FILTERS = {
    '占格最多': ('max_cells', '占格最多'),
    '最高品质': ('highest_quality', '最高品质'),
    '最高价值': ('highest_value', '最高价值'),
}

CAT_REGEX = '|'.join(CATEGORIES_RAW)
NUM_REGEX = r'(\d+(?:,\d{3})*(?:\.\d+)?)'


def normalize_ocr_text(text: str) -> str:
    """基础空白与全角标点规整，不改动语义。"""
    s = re.sub(r'\s+', '', text or '')
    s = s.replace('？', '?').replace('，', ',').replace('：', ':')
    # 去除前缀如 "索:"
    s = re.sub(r'^(?:公共线索|个人线索|竞拍线索|抢拍线索|提前竞拍线索|线索|索):', '', s)
    return s


def is_obvious_ui_noise(text: str) -> bool:
    """过滤切屏或终拍榜单渗透进卡位的明显非线索文本。"""
    s = normalize_ocr_text(text)
    if not s:
        return True
    if '暂无生日信' in s or re.fullmatch(r'\d+月\d+日?', s):
        return True
    # 纯数字/逗号/字母碎片（如终拍出价榜 1,750,0001,300,000）
    if re.fullmatch(r'[A-Za-z0-9,.\-+]+', s):
        return True
    if len(s) <= 4:
        return True
    return False


def parse_number_token(token: str) -> int | float:
    clean = token.replace(',', '')
    return float(clean) if '.' in clean else int(clean)


def canonical_category(raw: str) -> str:
    return CATEGORY_CANONICAL[raw]


def _make_reveal_result(
    type_id: str,
    type_name: str,
    scope: str,
    filter_name: str | None,
    attrs: tuple[str, ...],
    variant_slug: str,
    params: dict[str, Any],
    canonical_text: str,
    revealed_value: Any = None,
) -> dict[str, Any]:
    return {
        'effect_group': 'board_reveal',
        'type_id': type_id,
        'type_name': type_name,
        'scope': scope,
        'filter': filter_name,
        'revealed_attributes': list(attrs),
        'metric': None,
        'unit': None,
        'variant_id': f'{type_id}__{variant_slug}',
        'params': params,
        'canonical_text': canonical_text,
        'revealed_value': revealed_value,
    }


def _make_stat_result(
    type_id: str,
    type_name: str,
    scope: str,
    filter_name: str | None,
    metric: str,
    unit: str,
    variant_slug: str,
    params: dict[str, Any],
    canonical_text: str,
    revealed_value: Any = None,
) -> dict[str, Any]:
    return {
        'effect_group': 'numeric_stat',
        'type_id': type_id,
        'type_name': type_name,
        'scope': scope,
        'filter': filter_name,
        'revealed_attributes': None,
        'metric': metric,
        'unit': unit,
        'variant_id': f'{type_id}__{variant_slug}',
        'params': params,
        'canonical_text': canonical_text,
        'revealed_value': revealed_value,
    }


def _match_attr(attr_text: str) -> tuple[tuple[str, ...], str, str] | None:
    s = attr_text.strip('。.,')
    for pat, attrs, slug, label in ATTR_PATTERNS:
        if re.fullmatch(pat, s):
            return attrs, slug, label
    return None


def parse_clue_text(raw_text: str) -> dict[str, Any] | None:
    """将单条线索文案解析为稳定的 (type_id, variant_id) 与参数，不强行模糊合并。"""
    s = normalize_ocr_text(raw_text)
    if is_obvious_ui_noise(s):
        return None
    # 去掉尾部句号便于匹配，但保留中间结构
    body = s.rstrip('。.')

    # 1. 随机显示 N 件极值藏品的 <属性>
    m = re.fullmatch(
        r'随机显示(\d+)件(占格最多|最高品质|最高价值)的?藏品的(.+)',
        body,
    )
    if m:
        cnt = int(m.group(1))
        ext_cn = m.group(2)
        attr_info = _match_attr(m.group(3))
        if attr_info:
            attrs, attr_slug, attr_label = attr_info
            ext_slug, ext_label = EXTREME_FILTERS[ext_cn]
            type_id = f'reveal_{ext_slug}_item_{attr_slug}'
            type_name = f'随机显示{ext_label}藏品的{attr_label}'
            mid = '的' if attr_slug == 'full_info' else ''
            canonical = f'随机显示{cnt}件{ext_label}{mid}藏品的{attr_label}。'
            return _make_reveal_result(
                type_id, type_name, 'extreme_item', ext_slug, attrs,
                f'count_{cnt}', {'count': cnt}, canonical,
            )

    # 2. 随机显示 N 件藏品的 <属性>
    m = re.fullmatch(r'随机显示(\d+)件藏品的(.+)', body)
    if m:
        cnt = int(m.group(1))
        attr_info = _match_attr(m.group(2))
        if attr_info:
            attrs, attr_slug, attr_label = attr_info
            type_id = f'reveal_random_items_{attr_slug}'
            type_name = f'随机显示藏品的{attr_label}'
            canonical = f'随机显示{cnt}件藏品的{attr_label}。'
            return _make_reveal_result(
                type_id, type_name, 'random_items', None, attrs,
                f'count_{cnt}', {'count': cnt}, canonical,
            )

    # 3. 显示所有藏品的 <属性>
    m = re.fullmatch(r'显示所有藏品的(.+)', body)
    if m:
        attr_info = _match_attr(m.group(1))
        if attr_info:
            attrs, attr_slug, attr_label = attr_info
            type_id = f'reveal_all_{attr_slug}'
            type_name = f'显示所有藏品的{attr_label}'
            canonical = f'显示所有藏品的{attr_label}。'
            return _make_reveal_result(
                type_id, type_name, 'all', None, attrs,
                'default', {}, canonical,
            )

    # 4. 显示所有 <品质> 级藏品的 <属性>
    m = re.fullmatch(r'显示所有([CBASZ])级藏品的(.+)', body)
    if m:
        rank = m.group(1)
        attr_info = _match_attr(m.group(2))
        if attr_info:
            attrs, attr_slug, attr_label = attr_info
            type_id = f'reveal_rank_{attr_slug}'
            type_name = f'显示指定品质藏品的{attr_label}'
            canonical = f'显示所有{rank}级藏品的{attr_label}。'
            return _make_reveal_result(
                type_id, type_name, 'rank', 'rank', attrs,
                f'rank_{rank}', {'rank': rank}, canonical,
            )

    # 5. 显示 <品类> 类藏品的 <属性>
    m = re.fullmatch(rf'显示({CAT_REGEX})类?藏品的(.+)', body)
    if m:
        cat = canonical_category(m.group(1))
        attr_info = _match_attr(m.group(2))
        if attr_info:
            attrs, attr_slug, attr_label = attr_info
            type_id = f'reveal_category_{attr_slug}'
            type_name = f'显示指定品类藏品的{attr_label}'
            disp = CATEGORY_DISPLAY_CARD[cat]
            canonical = f'显示{disp}藏品的{attr_label}。'
            return _make_reveal_result(
                type_id, type_name, 'category', 'category', attrs,
                f'cat_{CATEGORY_SLUG[cat]}', {'category': cat}, canonical,
            )

    # 6. 随机选择 K 种品类，显示所选/该品类全部/所有藏品的 <属性>
    m = re.fullmatch(
        r'随机选择(\d+)种品类,?显示(?:所选|该)品类的?(?:全部|所有)藏品的(.+)',
        body,
    )
    if m:
        k = int(m.group(1))
        attr_info = _match_attr(m.group(2))
        if attr_info:
            attrs, attr_slug, attr_label = attr_info
            type_id = f'reveal_random_categories_{attr_slug}'
            type_name = f'随机选择品类并显示全部藏品的{attr_label}'
            if attr_slug == 'full_info':
                canonical = f'随机选择{k}种品类，显示该品类的所有藏品的完整信息。'
            else:
                canonical = f'随机选择{k}种品类，显示所选品类全部藏品的{attr_label}。'
            return _make_reveal_result(
                type_id, type_name, 'random_categories', None, attrs,
                f'category_count_{k}', {'category_count': k}, canonical,
            )

    # 7. 已揭示 <品类1>[、<品类2>] 品类下全部藏品的品质与品类信息 / 完整信息（随机品类线索的揭晓形态）
    m = re.fullmatch(
        rf'已揭示((?:{CAT_REGEX})(?:[、,](?:{CAT_REGEX}))*)品类下全部藏品的(品质与品类信息|完整信息)',
        body,
    )
    if m:
        cats_raw = re.split(r'[、,]', m.group(1))
        cats = [canonical_category(c) for c in cats_raw]
        k = len(cats)
        if m.group(2) == '完整信息':
            type_id = 'reveal_random_categories_full_info'
            type_name = '随机选择品类并显示全部藏品的完整信息'
            canonical = f'随机选择{k}种品类，显示该品类的所有藏品的完整信息。'
            attrs = ('full_info',)
        else:
            type_id = 'reveal_random_categories_quality'
            type_name = '随机选择品类并显示全部藏品的品质'
            canonical = f'随机选择{k}种品类，显示所选品类全部藏品的品质。'
            attrs = ('quality',)
        return _make_reveal_result(
            type_id, type_name, 'random_categories', None, attrs,
            f'category_count_{k}', {'category_count': k}, canonical,
            revealed_value={'categories': cats},
        )

    # 8. 本场藏品的最高品质为 ？ / <RANK>
    m = re.fullmatch(r'(?:本场|所有)?藏品的最高品质(?:为|是)(\?|[CBASZ])级?', body)
    if m:
        val = None if m.group(1) == '?' else m.group(1)
        return _make_stat_result(
            'stat_all_highest_quality', '全仓藏品最高品质', 'all', None,
            'highest_quality', 'quality', 'default', {},
            '本场藏品的最高品质为？', revealed_value=val,
        )

    # 9. 全仓数值线索：总数量 / 总占格数 / 总价值 / 平均单件价值 / 占格每格的均价
    m = re.fullmatch(rf'所有藏品的总数量(?:为|是)(\?|{NUM_REGEX})件?', body)
    if m:
        val = None if m.group(1) == '?' else parse_number_token(m.group(1))
        return _make_stat_result(
            'stat_all_count', '全仓藏品总数量', 'all', None,
            'count', 'item', 'default', {},
            '所有藏品的总数量为？件。', revealed_value=val,
        )

    m = re.fullmatch(rf'所有藏品的总占格数(?:为|是)(\?|{NUM_REGEX})格?', body)
    if m:
        val = None if m.group(1) == '?' else parse_number_token(m.group(1))
        return _make_stat_result(
            'stat_all_total_cells', '全仓藏品总占格数', 'all', None,
            'total_cells', 'cell', 'default', {},
            '所有藏品的总占格数为？格。', revealed_value=val,
        )

    m = re.fullmatch(rf'所有藏品的总价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        val = None if m.group(1) == '?' else parse_number_token(m.group(1))
        return _make_stat_result(
            'stat_all_total_value', '全仓藏品总价值', 'all', None,
            'total_value', 'coin', 'default', {},
            '所有藏品的总价值为？', revealed_value=val,
        )

    m = re.fullmatch(rf'所有藏品的平均单件价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        val = None if m.group(1) == '?' else parse_number_token(m.group(1))
        return _make_stat_result(
            'stat_all_avg_per_item', '全仓藏品平均单件价值', 'all', None,
            'avg_per_item', 'coin/item', 'default', {},
            '所有藏品的平均单件价值为？', revealed_value=val,
        )

    m = re.fullmatch(rf'所有藏品占格每格的均价(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        val = None if m.group(1) == '?' else parse_number_token(m.group(1))
        return _make_stat_result(
            'stat_all_avg_per_cell', '全仓藏品每格均价', 'all', None,
            'avg_per_cell', 'coin/cell', 'default', {},
            '所有藏品占格每格的均价为？', revealed_value=val,
        )

    # 10. 指定品质数值线索
    m = re.fullmatch(rf'所有([CBASZ])级藏品的总数量(?:为|是)(\?|{NUM_REGEX})件?', body)
    if m:
        rank = m.group(1)
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        return _make_stat_result(
            'stat_rank_count', '指定品质藏品总数量', 'rank', 'rank',
            'count', 'item', f'rank_{rank}', {'rank': rank},
            f'所有{rank}级藏品的总数量为？件。', revealed_value=val,
        )

    m = re.fullmatch(rf'所有([CBASZ])级藏品的总占格数(?:为|是)(\?|{NUM_REGEX})格?', body)
    if m:
        rank = m.group(1)
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        return _make_stat_result(
            'stat_rank_total_cells', '指定品质藏品总占格数', 'rank', 'rank',
            'total_cells', 'cell', f'rank_{rank}', {'rank': rank},
            f'所有{rank}级藏品的总占格数为？格。', revealed_value=val,
        )

    m = re.fullmatch(rf'所有([CBASZ])级藏品的总价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        rank = m.group(1)
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        return _make_stat_result(
            'stat_rank_total_value', '指定品质藏品总价值', 'rank', 'rank',
            'total_value', 'coin', f'rank_{rank}', {'rank': rank},
            f'所有{rank}级藏品的总价值为？', revealed_value=val,
        )

    m = re.fullmatch(rf'所有([CBASZ])级藏品的平均单件价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        rank = m.group(1)
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        return _make_stat_result(
            'stat_rank_avg_per_item', '指定品质藏品平均单件价值', 'rank', 'rank',
            'avg_per_item', 'coin/item', f'rank_{rank}', {'rank': rank},
            f'所有{rank}级藏品的平均单件价值为？', revealed_value=val,
        )

    # 11. 指定品类数值线索
    m = re.fullmatch(rf'({CAT_REGEX})类?藏品的总价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        cat = canonical_category(m.group(1))
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        disp = CATEGORY_DISPLAY_CARD[cat]
        return _make_stat_result(
            'stat_category_total_value', '指定品类藏品总价值', 'category', 'category',
            'total_value', 'coin', f'cat_{CATEGORY_SLUG[cat]}', {'category': cat},
            f'{disp}藏品的总价值为？', revealed_value=val,
        )

    m = re.fullmatch(rf'({CAT_REGEX})类?藏品的平均单件价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        cat = canonical_category(m.group(1))
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        disp = CATEGORY_DISPLAY_CARD[cat]
        return _make_stat_result(
            'stat_category_avg_per_item', '指定品类藏品平均单件价值', 'category', 'category',
            'avg_per_item', 'coin/item', f'cat_{CATEGORY_SLUG[cat]}', {'category': cat},
            f'{disp}藏品的平均单件价值为？', revealed_value=val,
        )

    m = re.fullmatch(rf'({CAT_REGEX})类?藏品的总数量(?:为|是)(\?|{NUM_REGEX})件?', body)
    if m:
        cat = canonical_category(m.group(1))
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        disp = CATEGORY_DISPLAY_CARD[cat]
        return _make_stat_result(
            'stat_category_count', '指定品类藏品总数量', 'category', 'category',
            'count', 'item', f'cat_{CATEGORY_SLUG[cat]}', {'category': cat},
            f'{disp}藏品的总数量为？件。', revealed_value=val,
        )

    m = re.fullmatch(rf'({CAT_REGEX})类?藏品的总占格数(?:为|是)(\?|{NUM_REGEX})格?', body)
    if m:
        cat = canonical_category(m.group(1))
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        disp = CATEGORY_DISPLAY_CARD[cat]
        return _make_stat_result(
            'stat_category_total_cells', '指定品类藏品总占格数', 'category', 'category',
            'total_cells', 'cell', f'cat_{CATEGORY_SLUG[cat]}', {'category': cat},
            f'{disp}藏品的总占格数为？格。', revealed_value=val,
        )

    # 12. 固定占格数藏品的平均单件价值
    m = re.fullmatch(rf'所有占格恰好为(\d+)格的藏品,其平均单件价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        cells = int(m.group(1))
        val = None if m.group(2) == '?' else parse_number_token(m.group(2))
        return _make_stat_result(
            'stat_item_size_avg_per_item', '指定占格数藏品平均单件价值', 'item_size', 'item_size',
            'avg_per_item', 'coin/item', f'cells_{cells}', {'cells': cells},
            f'所有占格恰好为{cells}格的藏品，其平均单件价值为？', revealed_value=val,
        )

    # 13. 随机 1 件极值藏品的价值 / 占格数
    m = re.fullmatch(rf'随机(\d+)件(占格最多|最高品质|最高价值)藏品的价值(?:为|是)(\?|{NUM_REGEX})', body)
    if m:
        cnt = int(m.group(1))
        ext_slug, ext_label = EXTREME_FILTERS[m.group(2)]
        val = None if m.group(3) == '?' else parse_number_token(m.group(3))
        return _make_stat_result(
            f'stat_{ext_slug}_item_value', f'随机{ext_label}藏品价值', 'extreme_item', ext_slug,
            'item_value', 'coin', f'count_{cnt}', {'count': cnt},
            f'随机{cnt}件{ext_label}藏品的价值为？', revealed_value=val,
        )

    m = re.fullmatch(rf'随机(\d+)件(占格最多|最高品质|最高价值)藏品的占格数(?:为|是)(\?|{NUM_REGEX})格?', body)
    if m:
        cnt = int(m.group(1))
        ext_slug, ext_label = EXTREME_FILTERS[m.group(2)]
        val = None if m.group(3) == '?' else parse_number_token(m.group(3))
        return _make_stat_result(
            f'stat_{ext_slug}_item_cells', f'随机{ext_label}藏品占格数', 'extreme_item', ext_slug,
            'item_cells', 'cell', f'count_{cnt}', {'count': cnt},
            f'随机{cnt}件{ext_label}藏品的占格数为？格。', revealed_value=val,
        )

    return None


def normalized_frame(frame: np.ndarray) -> np.ndarray:
    h, w = frame.shape[:2]
    if (w, h) == (1922, 1112):
        return frame
    client = cv2.resize(frame, (1920, 1080))
    return cv2.copyMakeBorder(client, 31, 1, 1, 1, cv2.BORDER_CONSTANT)


def load_icon_templates() -> dict[str, np.ndarray]:
    tpl_dir = Path(__file__).resolve().parent / 'clue_icon_templates'
    templates: dict[str, np.ndarray] = {}
    if not tpl_dir.is_dir():
        return templates
    for p in sorted(tpl_dir.glob('*.png')):
        img = cv2.imread(str(p), cv2.IMREAD_GRAYSCALE)
        if img is not None:
            templates[p.stem] = img.astype(np.float32)
    return templates


ICON_TEMPLATES = load_icon_templates()


def inspect_card_visual(image_path: Path, slot: int) -> dict[str, Any]:
    """从清晰截图提取星级（星数与徽章色双重校验）与图标类别（模板匹配）。"""
    if not image_path.exists():
        return {'ok': False, 'reason': 'missing_image'}
    bgr = cv2.imread(str(image_path))
    if bgr is None:
        return {'ok': False, 'reason': 'unreadable_image'}
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    frame = normalized_frame(rgb)
    off = SLOT_OFFSETS.get(slot, 0)

    # 检查卡片徽章区域是否非黑（防止空面板）
    badge = frame[275 + off : 465 + off, 1165 : 1340]
    if float(badge.mean()) < 15.0:
        return {'ok': False, 'reason': 'blank_slot'}

    hsv = cv2.cvtColor(badge, cv2.COLOR_RGB2HSV)

    # 1) 从图标圆圈颜色判断品级色 -> 星级
    icon_hsv = hsv[35:105, 50:125]
    sat_mask = (icon_hsv[:, :, 1] > 85) & (icon_hsv[:, :, 2] > 75)
    sat_ratio = float(sat_mask.mean())
    hue_stars: int | None = None
    color_name = 'unknown'
    if sat_ratio < 0.06:
        hue_stars, color_name = 1, 'grey'
    elif sat_mask.sum() >= 60:
        med_hue = float(np.median(icon_hsv[:, :, 0][sat_mask]))
        if med_hue <= 10 or med_hue >= 165:
            hue_stars, color_name = 6, 'red'
        elif 14 <= med_hue <= 34:
            hue_stars, color_name = 5, 'gold'
        elif 55 <= med_hue <= 85:
            hue_stars, color_name = 2, 'green'
        elif 90 <= med_hue <= 115:
            hue_stars, color_name = 3, 'blue'
        elif 120 <= med_hue <= 155:
            hue_stars, color_name = 4, 'purple'

    # 2) 从固定星行 y_local in [122, 136] 数金色四角星（避开 5★ 金色图标底边）
    star_band = hsv[122:136, 18:158]
    star_mask = (
        (star_band[:, :, 0] >= 12) & (star_band[:, :, 0] <= 38)
        & (star_band[:, :, 1] > 110) & (star_band[:, :, 2] > 170)
    ).astype(np.uint8)
    n_labels, _, stats, _ = cv2.connectedComponentsWithStats(star_mask)
    star_comps = [
        i for i in range(1, n_labels)
        if stats[i, cv2.CC_STAT_AREA] >= 14
        and 4 <= stats[i, cv2.CC_STAT_WIDTH] <= 26
        and 4 <= stats[i, cv2.CC_STAT_HEIGHT] <= 18
    ]
    counted_stars = len(star_comps) if 1 <= len(star_comps) <= 6 else None

    # 3) 从图标内圈亮度通道匹配图标形状模板
    icon_name: str | None = None
    icon_score = 0.0
    if ICON_TEMPLATES:
        pad = 6
        search = frame[326 + off - pad : 374 + off + pad, 1229 - pad : 1277 + pad].max(axis=2).astype(np.float32)
        ranked = sorted(
            ((float(cv2.matchTemplate(search, tpl, cv2.TM_CCOEFF_NORMED).max()), name)
             for name, tpl in ICON_TEMPLATES.items()),
            reverse=True,
        )
        best_score, best_name = ranked[0]
        second_score = ranked[1][0] if len(ranked) > 1 else 0.0
        icon_score = best_score
        if best_score >= 0.78 and (best_score - second_score) >= 0.12:
            icon_name = best_name

    agreed = hue_stars is not None and counted_stars == hue_stars
    return {
        'ok': True,
        'stars': hue_stars if agreed else None,
        'counted_stars': counted_stars,
        'hue_stars': hue_stars,
        'badge_color': color_name,
        'stars_confirmed': agreed,
        'icon_type': icon_name,
        'icon_score': round(icon_score, 3),
    }


def check_no_bidder_visual(image_path: Path, slot: int) -> bool | None:
    """核实拍卖卡位当前是否无人出价（出价人头像区无高亮徽章）。"""
    if not image_path.exists():
        return None
    bgr = cv2.imread(str(image_path))
    if bgr is None:
        return None
    rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGB)
    frame = normalized_frame(rgb)
    off = SLOT_OFFSETS.get(slot, 0)
    row_y = 395 + off
    bidders = frame[row_y - 19 : row_y + 20, 1350:1392]
    hsv = cv2.cvtColor(bidders, cv2.COLOR_RGB2HSV)
    has_leader = int(((hsv[:, :, 1] > 145) & (hsv[:, :, 2] > 138)).sum()) >= 65
    return not has_leader


def infer_icon_type(parsed: dict[str, Any]) -> str:
    """根据效果类型给出预期图标类别（可与截图复核交叉验证）。"""
    if parsed['effect_group'] == 'numeric_stat':
        metric = parsed['metric']
        if metric == 'count':
            return 'calculator'
        if metric in ('total_cells', 'item_cells'):
            return 'grid'
        if metric in ('total_value', 'avg_per_item', 'avg_per_cell', 'item_value'):
            return 'coin'
        if metric == 'highest_quality':
            return 'diamond'
        return 'unknown'
    attrs = set(parsed['revealed_attributes'] or ())
    if 'full_info' in attrs:
        return 'magnifier'
    if 'outline' in attrs:
        return 'outline_cube'
    return 'diamond'


def extract_match(mdir: Path) -> dict[str, Any]:
    """从单个对局目录提取去重后的卡位实例、公示实例与复核项。"""
    ev_file = mdir / 'events.jsonl'
    if not ev_file.exists():
        return {'match_dir': mdir.name, 'match_id': mdir.name, 'venue': '未知', 'instances': [], 'review': []}

    venue: str | None = None
    match_id: str | None = None
    character: dict[str, Any] = {}
    observations: list[dict[str, Any]] = []
    confirmed_clues_all: dict[str, dict[str, Any]] = {}

    with ev_file.open('r', encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)
            if rec.get('event') != 'observation':
                continue
            snap = rec.get('snapshot') or {}
            if snap.get('match_id'):
                match_id = snap['match_id']
            if snap.get('venue'):
                venue = snap['venue']
            ch = snap.get('character') or {}
            if ch.get('name') or ch.get('skill'):
                character = {'name': ch.get('name'), 'skill': ch.get('skill')}
            for cc in snap.get('confirmed_clues') or []:
                if cc.get('id'):
                    confirmed_clues_all[cc['id']] = cc
            observations.append({
                'index': rec.get('index'),
                'time': rec.get('time'),
                'image': rec.get('image'),
                'phase': snap.get('phase'),
                'round': snap.get('round'),
                'clue_candidates': snap.get('clue_candidates') or [],
                'public_clue': snap.get('public_clue'),
                'new_clues': snap.get('new_clues') or [],
                'remaining_purchases': snap.get('remaining_purchases'),
            })

    venue = venue or '未知'
    match_id = match_id or mdir.name

    # 按 (round, phase) 分组
    phase_obs: dict[tuple[int | None, str], list[dict[str, Any]]] = defaultdict(list)
    for obs in observations:
        if obs['phase'] in ('CLUE_PURCHASE', 'CLUE_AUCTION', 'PUBLIC_CLUE'):
            phase_obs[(obs['round'], obs['phase'])].append(obs)

    instances: list[dict[str, Any]] = []
    review_items: list[dict[str, Any]] = []
    # 记录本回合购买/公示出现的变体，用于识别下一阶段首帧残影
    round_purchase_variants: dict[int | None, set[str]] = defaultdict(set)
    round_public_variants: dict[int | None, set[str]] = defaultdict(set)

    # 按回合顺序处理：CLUE_PURCHASE -> PUBLIC_CLUE -> CLUE_AUCTION
    phase_order = {'CLUE_PURCHASE': 0, 'PUBLIC_CLUE': 1, 'CLUE_AUCTION': 2}
    sorted_keys = sorted(
        phase_obs.keys(),
        key=lambda k: (k[0] if k[0] is not None else 99, phase_order.get(k[1], 9)),
    )

    for rnd, phase in sorted_keys:
        frames = phase_obs[(rnd, phase)]
        if phase in ('CLUE_PURCHASE', 'CLUE_AUCTION'):
            valid_btns = ('购买', '免费') if phase == 'CLUE_PURCHASE' else ('竞价',)
            # 识别哪些帧是正常的 3 选卡活跃帧，哪些是购买/获拍后的结果展示帧
            active_indices: list[int] = []
            for fi, fr in enumerate(frames):
                cands = fr['clue_candidates']
                valid_btn_count = sum(
                    1 for c in cands
                    if any(b in (c.get('status') or '') for b in valid_btns)
                )
                non_empty_slots = sum(1 for c in cands if normalize_ocr_text(c.get('description') or ''))
                if valid_btn_count >= 2 or (non_empty_slots >= 2 and valid_btn_count >= 1):
                    active_indices.append(fi)

            if not active_indices:
                # 可能是整个阶段空面板（如本轮已购 0/0）或只有单张残影
                non_empty_any = [
                    (fr['index'], fr['image'], c.get('slot'), c.get('description'), c.get('status'))
                    for fr in frames
                    for c in fr['clue_candidates']
                    if normalize_ocr_text(c.get('description') or '')
                ]
                if not non_empty_any:
                    # 确认无卡渲染的空面板，记录但不算缺漏卡
                    continue
                # 若只有单帧/少量帧，仍尝试按活跃帧处理
                active_indices = list(range(len(frames)))

            first_active = active_indices[0]
            last_active = active_indices[-1]
            active_frames = [frames[i] for i in active_indices]
            post_frames = frames[last_active + 1 :]

            phase_slot_instances: list[dict[str, Any]] = []

            for slot in (1, 2, 3):
                slot_obs = []
                for fr in active_frames:
                    c = next((x for x in fr['clue_candidates'] if x.get('slot') == slot), None)
                    if c is None:
                        continue
                    slot_obs.append({
                        'index': fr['index'],
                        'image': fr['image'],
                        'raw_text': c.get('description') or '',
                        'price': c.get('price'),
                        'next_bid': c.get('next_bid'),
                        'leading_bid': c.get('leading_bid'),
                        'opening_price': c.get('opening_price'),
                        'status': c.get('status') or '',
                        'available': c.get('available'),
                        'leading_self': c.get('leading_self'),
                        'outbid_self': c.get('outbid_self'),
                    })

                if not slot_obs:
                    continue

                # 切分换卡（若同一卡位在活跃帧中持续变为另一张不同变体的卡，则切为多个实例）
                segments: list[list[dict[str, Any]]] = []
                current_seg: list[dict[str, Any]] = []
                current_vid: str | None = None
                pending_swap: list[dict[str, Any]] = []
                pending_vid: str | None = None

                for so in slot_obs:
                    parsed = parse_clue_text(so['raw_text'])
                    vid = parsed['variant_id'] if parsed else None
                    if vid is None:
                        if pending_swap:
                            pending_swap.append(so)
                        else:
                            current_seg.append(so)
                    elif current_vid is None:
                        current_vid = vid
                        current_seg.append(so)
                    elif vid == current_vid:
                        if pending_swap:
                            current_seg.extend(pending_swap)
                            pending_swap.clear()
                            pending_vid = None
                        current_seg.append(so)
                    else:
                        # 遇到不同变体：只有连续出现 >=2 次才确认发生换卡，否则视为单帧残影/OCR冲突
                        if pending_vid == vid:
                            pending_swap.append(so)
                            if current_seg:
                                segments.append(current_seg)
                            current_seg = pending_swap
                            current_vid = vid
                            pending_swap = []
                            pending_vid = None
                        else:
                            if pending_swap:
                                current_seg.extend(pending_swap)
                            pending_swap = [so]
                            pending_vid = vid

                if pending_swap:
                    current_seg.extend(pending_swap)
                if current_seg:
                    segments.append(current_seg)

                for seg_idx, seg in enumerate(segments):
                    inst, rev = _build_card_instance(
                        mdir=mdir, match_id=match_id, venue=venue, character=character,
                        rnd=rnd, phase=phase, slot=slot, seg_idx=seg_idx, seg=seg,
                    )
                    if inst is not None:
                        phase_slot_instances.append(inst)
                        instances.append(inst)
                        if phase == 'CLUE_PURCHASE' and inst.get('parsed'):
                            round_purchase_variants[rnd].add(inst['parsed']['variant_id'])
                    review_items.extend(rev)

            # 将 post_frames（购买/获拍后在 slot 1 展示的结果）关联回对应实例，保存揭晓数值而不重复计数
            for fr in post_frames:
                c1 = next((x for x in fr['clue_candidates'] if x.get('slot') == 1), None)
                if not c1:
                    continue
                raw = c1.get('description') or ''
                parsed = parse_clue_text(raw)
                if not parsed or parsed.get('revealed_value') is None:
                    continue
                for inst in phase_slot_instances:
                    if inst.get('parsed') and inst['parsed']['variant_id'] == parsed['variant_id']:
                        inst['revealed_evidence'].append({
                            'frame_index': fr['index'],
                            'image': fr['image'],
                            'raw_text': raw,
                            'revealed_value': parsed['revealed_value'],
                        })
                        break

        elif phase == 'PUBLIC_CLUE':
            # 过滤首帧来自上一阶段 CLUE_PURCHASE 的残影
            parsed_frames = []
            for fr in frames:
                raw = fr.get('public_clue') or ''
                parsed = parse_clue_text(raw)
                parsed_frames.append((fr, raw, parsed))

            valid_vids = Counter(p['variant_id'] for _, _, p in parsed_frames if p)
            if not valid_vids:
                non_empty = [(fr['index'], fr['image'], raw) for fr, raw, _ in parsed_frames if not is_obvious_ui_noise(raw)]
                if non_empty:
                    review_items.append({
                        'category': 'unclassified',
                        'match_dir': mdir.name,
                        'match_id': match_id,
                        'venue': venue,
                        'round': rnd,
                        'phase': phase,
                        'slot': 1,
                        'raw_texts': sorted({x[2] for x in non_empty}),
                        'sample_image': str(mdir / non_empty[0][1]) if non_empty[0][1] else None,
                    })
                continue

            # 若出现多个变体，剔除仅在首帧且属于本回合已购线索的残影
            chosen_vid = valid_vids.most_common(1)[0][0]
            if len(valid_vids) > 1:
                filtered = [
                    (fr, raw, p) for idx_i, (fr, raw, p) in enumerate(parsed_frames)
                    if not (idx_i == 0 and p and p['variant_id'] in round_purchase_variants.get(rnd, set()) and p['variant_id'] != chosen_vid)
                ]
                parsed_frames = filtered

            matching = [(fr, raw, p) for fr, raw, p in parsed_frames if p and p['variant_id'] == chosen_vid]
            if not matching:
                continue
            # 选最完整原文（优先带揭晓值的）
            best_fr, best_raw, best_parsed = max(
                matching,
                key=lambda x: (x[2].get('revealed_value') is not None, len(x[1]), -(x[0]['index'] or 0)),
            )
            revealed_list = []
            seen_rev = set()
            for fr, raw, p in matching:
                rv = p.get('revealed_value')
                if rv is not None:
                    key = json.dumps(rv, ensure_ascii=False, sort_keys=True)
                    if key not in seen_rev:
                        seen_rev.add(key)
                        revealed_list.append({
                            'frame_index': fr['index'],
                            'image': fr['image'],
                            'raw_text': raw,
                            'revealed_value': rv,
                        })

            round_public_variants[rnd].add(chosen_vid)
            rep_img = best_fr['image'] or next((fr['image'] for fr, _, _ in matching if fr['image']), None)
            instances.append({
                'instance_key': f'{mdir.name}:r{rnd}:PUBLIC_CLUE:s1',
                'match_dir': mdir.name,
                'match_id': match_id,
                'venue': venue,
                'character': character,
                'round': rnd,
                'phase': 'PUBLIC_CLUE',
                'acquisition_mode': 'public',
                'slot': 1,
                'frame_count': len(frames),
                'matched_frame_count': len(matching),
                'raw_text': best_raw,
                'all_raw_texts': sorted({raw for _, raw, _ in parsed_frames if raw and not is_obvious_ui_noise(raw)}),
                'parsed': best_parsed,
                'price_info': {'mode': 'public', 'price': 0},
                'revealed_evidence': revealed_list,
                'sample_image': str(mdir / rep_img) if rep_img else None,
                'sample_frame_index': best_fr['index'],
                'candidate_images': [str(mdir / fr['image']) for fr, _, _ in matching if fr['image']][:5],
            })

    return {
        'match_dir': mdir.name,
        'match_id': match_id,
        'venue': venue,
        'character': character,
        'instances': instances,
        'review': review_items,
    }


def _build_card_instance(
    *,
    mdir: Path,
    match_id: str,
    venue: str,
    character: dict[str, Any],
    rnd: int | None,
    phase: str,
    slot: int,
    seg_idx: int,
    seg: list[dict[str, Any]],
) -> tuple[dict[str, Any] | None, list[dict[str, Any]]]:
    review: list[dict[str, Any]] = []
    parsed_obs = []
    unparsed_clean = []
    for so in seg:
        raw = so['raw_text']
        p = parse_clue_text(raw)
        if p:
            parsed_obs.append((so, p))
        elif not is_obvious_ui_noise(raw):
            unparsed_clean.append(so)

    if not parsed_obs:
        if unparsed_clean:
            rep = unparsed_clean[0]
            review.append({
                'category': 'unclassified',
                'match_dir': mdir.name,
                'match_id': match_id,
                'venue': venue,
                'round': rnd,
                'phase': phase,
                'slot': slot,
                'raw_texts': sorted({x['raw_text'] for x in unparsed_clean}),
                'sample_image': str(mdir / rep['image']) if rep['image'] else None,
                'frame_index': rep['index'],
            })
        return None, review

    vid_counts = Counter(p['variant_id'] for _, p in parsed_obs)
    best_vid = vid_counts.most_common(1)[0][0]
    if len(vid_counts) > 1:
        review.append({
            'category': 'ocr_conflict',
            'match_dir': mdir.name,
            'match_id': match_id,
            'venue': venue,
            'round': rnd,
            'phase': phase,
            'slot': slot,
            'variants_seen': dict(vid_counts),
            'raw_texts': sorted({so['raw_text'] for so, _ in parsed_obs}),
            'sample_image': str(mdir / parsed_obs[0][0]['image']) if parsed_obs[0][0]['image'] else None,
        })

    matching = [(so, p) for so, p in parsed_obs if p['variant_id'] == best_vid]
    # 选最完整的未揭晓原文（若全为揭晓原文则选最长）
    best_so, best_p = max(
        matching,
        key=lambda x: (x[1].get('revealed_value') is None, len(x[0]['raw_text']), -(x[0]['index'] or 0)),
    )

    revealed_list = []
    seen_rev = set()
    for so, p in matching:
        rv = p.get('revealed_value')
        if rv is not None:
            key = json.dumps(rv, ensure_ascii=False, sort_keys=True)
            if key not in seen_rev:
                seen_rev.add(key)
                revealed_list.append({
                    'frame_index': so['index'],
                    'image': so['image'],
                    'raw_text': so['raw_text'],
                    'revealed_value': rv,
                })

    # 价格统计
    acq_mode = 'purchase' if phase == 'CLUE_PURCHASE' else 'auction'
    price_info: dict[str, Any] = {'mode': acq_mode}
    if acq_mode == 'purchase':
        paid_prices = Counter()
        free_count = 0
        for so, _ in matching:
            st = so['status']
            pr = so['price']
            if '免费' in st or pr == 0:
                free_count += 1
            elif ('购买' in st or '已达上限' in st) and isinstance(pr, int) and pr >= 100:
                paid_prices[pr] += 1
        chosen_price = paid_prices.most_common(1)[0][0] if paid_prices else (0 if free_count else None)
        price_info.update({
            'purchase_price': chosen_price,
            'is_free': free_count > 0 and not paid_prices,
            'raw_prices': dict(sorted(paid_prices.items())),
        })
        if chosen_price is None:
            review.append({
                'category': 'price_uncertain',
                'reason': 'purchase_price_missing',
                'match_dir': mdir.name,
                'match_id': match_id,
                'venue': venue,
                'round': rnd,
                'phase': phase,
                'slot': slot,
                'variant_id': best_vid,
                'sample_image': str(mdir / best_so['image']) if best_so['image'] else None,
            })
    else:
        # CLUE_AUCTION：严格区分「无人出价时的可证实起拍价」与「观察到的下一次竞价」
        no_bid_prices = Counter()
        no_bid_evidence = None
        next_bids = set()
        leading_bids = set()
        for so, _ in matching:
            st = so['status']
            nb = so['next_bid']
            lb = so['leading_bid']
            if '竞价' not in st:
                continue
            if isinstance(nb, int) and nb >= 100:
                next_bids.add(nb)
            if isinstance(lb, int) and lb >= 100:
                leading_bids.add(lb)
            # 无人出价条件：leading_bid is None 且非本人领先/被超，且 next_bid 合理
            if lb is None and not so['leading_self'] and not so['outbid_self'] and isinstance(nb, int) and nb >= 100:
                no_bid_prices[nb] += 1
                if no_bid_evidence is None and so['image']:
                    no_bid_evidence = {'frame_index': so['index'], 'image': str(mdir / so['image']), 'price': nb}

        verified_opening: int | None = None
        if no_bid_prices:
            cand_opening = no_bid_prices.most_common(1)[0][0]
            # 额外用截图核实该无人出价帧确实没有出价人头像徽章
            if no_bid_evidence and check_no_bidder_visual(Path(no_bid_evidence['image']), slot) is False:
                verified_opening = None
            else:
                verified_opening = cand_opening

        price_info.update({
            'verified_opening_price': verified_opening,
            'observed_next_bids': sorted(next_bids),
            'observed_leading_bids': sorted(leading_bids),
            'no_bid_evidence': no_bid_evidence,
        })
        if verified_opening is None:
            review.append({
                'category': 'price_uncertain',
                'reason': 'auction_opening_price_unverified',
                'match_dir': mdir.name,
                'match_id': match_id,
                'venue': venue,
                'round': rnd,
                'phase': phase,
                'slot': slot,
                'variant_id': best_vid,
                'observed_next_bids': sorted(next_bids),
                'observed_leading_bids': sorted(leading_bids),
                'sample_image': str(mdir / best_so['image']) if best_so['image'] else None,
            })

    rep_img = best_so['image'] or next((so['image'] for so, _ in matching if so['image']), None)
    if rep_img is None or not (mdir / rep_img).exists():
        review.append({
            'category': 'missing_screenshot',
            'match_dir': mdir.name,
            'match_id': match_id,
            'venue': venue,
            'round': rnd,
            'phase': phase,
            'slot': slot,
            'variant_id': best_vid,
        })

    # 优先挑有有效按钮的清晰帧供视觉提取
    clear_imgs = [
        str(mdir / so['image']) for so, _ in matching
        if so['image'] and (mdir / so['image']).exists()
        and any(b in so['status'] for b in ('购买', '免费', '竞价'))
    ]
    if not clear_imgs:
        clear_imgs = [str(mdir / so['image']) for so, _ in matching if so['image'] and (mdir / so['image']).exists()]

    inst = {
        'instance_key': f'{mdir.name}:r{rnd}:{phase}:s{slot}:seg{seg_idx}',
        'match_dir': mdir.name,
        'match_id': match_id,
        'venue': venue,
        'character': character,
        'round': rnd,
        'phase': phase,
        'acquisition_mode': acq_mode,
        'slot': slot,
        'frame_count': len(seg),
        'matched_frame_count': len(matching),
        'raw_text': best_so['raw_text'],
        'all_raw_texts': sorted({so['raw_text'] for so in seg if so['raw_text'] and not is_obvious_ui_noise(so['raw_text'])}),
        'parsed': best_p,
        'price_info': price_info,
        'revealed_evidence': revealed_list,
        'sample_image': str(mdir / rep_img) if rep_img else None,
        'sample_frame_index': best_so['index'],
        'candidate_images': clear_imgs[:5],
    }
    return inst, review


def aggregate_catalog(
    match_results: list[dict[str, Any]],
    *,
    skip_images: bool = False,
    existing_catalog: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """汇总所有对局实例为稳定排序的 clue-catalog.json 与 clue-catalog-review.json。"""
    # 若增量合并，先提取已有目录中的已处理对局列表与变体计数
    processed_match_dirs: list[str] = []
    if existing_catalog:
        processed_match_dirs = list(existing_catalog.get('processed_match_dirs') or [])

    all_instances: list[dict[str, Any]] = []
    all_reviews: list[dict[str, Any]] = []
    match_venues: Counter[str] = Counter()
    phase_instance_counts: Counter[str] = Counter()
    venue_phase_instances: dict[str, Counter[str]] = defaultdict(Counter)

    for mr in match_results:
        processed_match_dirs.append(mr['match_dir'])
        match_venues[mr['venue']] += 1
        for inst in mr['instances']:
            all_instances.append(inst)
            phase_instance_counts[inst['phase']] += 1
            venue_phase_instances[mr['venue']][inst['phase']] += 1
        all_reviews.extend(mr['review'])

    # 按 type_id -> variant_id 归并
    types_map: dict[str, dict[str, Any]] = {}
    variants_instances: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for inst in all_instances:
        p = inst['parsed']
        tid = p['type_id']
        vid = p['variant_id']
        if tid not in types_map:
            types_map[tid] = {
                'type_id': tid,
                'type_name': p['type_name'],
                'effect_group': p['effect_group'],
                'scope': p['scope'],
                'filter': p['filter'],
                'revealed_attributes': p['revealed_attributes'],
                'metric': p['metric'],
                'unit': p['unit'],
                'icon_type': infer_icon_type(p),
                'variants': {},
            }
        variants_instances[vid].append(inst)

    # 为每个变体聚合统计、价格、星级与证据
    for vid in sorted(variants_instances.keys()):
        v_insts = sorted(variants_instances[vid], key=lambda x: x['instance_key'])
        p0 = v_insts[0]['parsed']
        tid = p0['type_id']

        occ_by_phase = Counter(x['phase'] for x in v_insts)
        occ_by_venue = Counter(x['venue'] for x in v_insts)
        unique_matches = sorted({x['match_dir'] for x in v_insts})

        # 价格按场次和获取方式分开统计
        prices_by_venue: dict[str, dict[str, Any]] = {}
        for v_name in VENUES:
            v_subset = [x for x in v_insts if x['venue'] == v_name]
            if not v_subset:
                continue
            purch_paid = Counter()
            purch_free = 0
            auc_opening = Counter()
            auc_next = Counter()
            auc_lead = Counter()
            auc_unverified = 0
            pub_count = 0

            for x in v_subset:
                pi = x['price_info']
                mode = pi['mode']
                if mode == 'purchase':
                    if pi.get('is_free'):
                        purch_free += 1
                    elif isinstance(pi.get('purchase_price'), int):
                        purch_paid[pi['purchase_price']] += 1
                elif mode == 'auction':
                    op = pi.get('verified_opening_price')
                    if isinstance(op, int):
                        auc_opening[op] += 1
                    else:
                        auc_unverified += 1
                    for nb in pi.get('observed_next_bids') or []:
                        auc_next[nb] += 1
                    for lb in pi.get('observed_leading_bids') or []:
                        auc_lead[lb] += 1
                elif mode == 'public':
                    pub_count += 1

            entry: dict[str, Any] = {}
            if purch_paid or purch_free:
                entry['purchase'] = {
                    'paid_prices': {str(k): v for k, v in sorted(purch_paid.items())},
                    'min_paid': min(purch_paid) if purch_paid else None,
                    'max_paid': max(purch_paid) if purch_paid else None,
                    'free_count': purch_free,
                }
            if auc_opening or auc_next or auc_unverified:
                entry['auction'] = {
                    'verified_opening_prices': {str(k): v for k, v in sorted(auc_opening.items())},
                    'unverified_opening_count': auc_unverified,
                    'observed_next_bids': {str(k): v for k, v in sorted(auc_next.items())},
                    'observed_leading_bids': {str(k): v for k, v in sorted(auc_lead.items())},
                }
            if pub_count:
                entry['public'] = {'count': pub_count, 'price': 0}
            if entry:
                prices_by_venue[v_name] = entry

        # 从清晰截图提取星级与图标（最多抽查 5 张不同实例的清晰截图并投票）
        stars_votes: Counter[int] = Counter()
        color_votes: Counter[str] = Counter()
        icon_votes: Counter[str] = Counter()
        visual_checked = 0
        if not skip_images:
            for inst in v_insts:
                if visual_checked >= 5:
                    break
                for img_str in inst.get('candidate_images') or []:
                    res = inspect_card_visual(Path(img_str), inst['slot'])
                    if res.get('ok') and res.get('stars_confirmed'):
                        stars_votes[res['stars']] += 1
                        color_votes[res['badge_color']] += 1
                        if res.get('icon_type'):
                            icon_votes[res['icon_type']] += 1
                        visual_checked += 1
                        break

        stars: int | None = None
        stars_status = 'unverified'
        if len(stars_votes) == 1:
            stars = next(iter(stars_votes))
            stars_status = 'confirmed'
        elif len(stars_votes) > 1:
            stars = stars_votes.most_common(1)[0][0]
            stars_status = 'conflict'
            all_reviews.append({
                'category': 'visual_uncertain',
                'reason': 'stars_conflict',
                'variant_id': vid,
                'stars_votes': dict(sorted(stars_votes.items())),
                'sample_image': v_insts[0].get('sample_image'),
            })
        elif not skip_images:
            stars_status = 'needs_review'
            all_reviews.append({
                'category': 'visual_uncertain',
                'reason': 'stars_not_confirmed',
                'variant_id': vid,
                'sample_image': v_insts[0].get('sample_image'),
            })

        icon_type: str | None = None
        icon_status = 'unverified'
        if len(icon_votes) == 1:
            icon_type = next(iter(icon_votes))
            icon_status = 'confirmed'
        elif len(icon_votes) > 1:
            icon_type = icon_votes.most_common(1)[0][0]
            icon_status = 'conflict'
            all_reviews.append({
                'category': 'visual_uncertain',
                'reason': 'icon_conflict',
                'variant_id': vid,
                'icon_votes': dict(sorted(icon_votes.items())),
                'sample_image': v_insts[0].get('sample_image'),
            })
        elif not skip_images:
            icon_status = 'needs_review'
            all_reviews.append({
                'category': 'visual_uncertain',
                'reason': 'icon_not_confirmed',
                'variant_id': vid,
                'sample_image': v_insts[0].get('sample_image'),
            })

        # 收集代表性证据（每个阶段至多 3 条，并优先包含有揭晓数值与无人出价起拍价的样本）
        evidence_samples: list[dict[str, Any]] = []
        for ph in ('CLUE_PURCHASE', 'CLUE_AUCTION', 'PUBLIC_CLUE'):
            ph_list = [x for x in v_insts if x['phase'] == ph]
            if not ph_list:
                continue
            ph_list.sort(
                key=lambda x: (
                    0 if x['sample_image'] else 1,
                    0 if x['revealed_evidence'] else 1,
                    0 if x['price_info'].get('verified_opening_price') is not None else 1,
                    x['instance_key'],
                )
            )
            for x in ph_list[:3]:
                evidence_samples.append({
                    'instance_key': x['instance_key'],
                    'match_dir': x['match_dir'],
                    'match_id': x['match_id'],
                    'venue': x['venue'],
                    'round': x['round'],
                    'phase': x['phase'],
                    'slot': x['slot'],
                    'raw_text': x['raw_text'],
                    'image': x['sample_image'],
                    'frame_index': x['sample_frame_index'],
                    'price_info': x['price_info'],
                    'revealed_evidence': x['revealed_evidence'][:2],
                })

        # 汇总已揭晓结果样本（去重最多 10 条）
        revealed_samples = []
        seen_rv = set()
        for x in v_insts:
            for rv in x['revealed_evidence']:
                key = (x['match_dir'], json.dumps(rv['revealed_value'], ensure_ascii=False, sort_keys=True))
                if key not in seen_rv:
                    seen_rv.add(key)
                    revealed_samples.append({
                        'match_dir': x['match_dir'],
                        'round': x['round'],
                        'phase': x['phase'],
                        'value': rv['revealed_value'],
                        'raw_text': rv['raw_text'],
                        'image': str(Path(x['sample_image']).parent / rv['image']) if (x['sample_image'] and rv.get('image')) else None,
                    })
                    if len(revealed_samples) >= 10:
                        break
            if len(revealed_samples) >= 10:
                break

        confidence = 'confirmed' if (evidence_samples and stars_status == 'confirmed' and icon_status == 'confirmed') else 'needs_review'

        types_map[tid]['variants'][vid] = {
            'variant_id': vid,
            'type_id': tid,
            'canonical_text': p0['canonical_text'],
            'params': p0['params'],
            'stars': stars,
            'badge_color': color_votes.most_common(1)[0][0] if color_votes else None,
            'stars_status': stars_status,
            'icon_type': icon_type,
            'icon_status': icon_status,
            'confidence': confidence,
            'occurrence_count': len(v_insts),
            'match_count': len(unique_matches),
            'occurrences_by_phase': dict(sorted(occ_by_phase.items())),
            'occurrences_by_venue': dict(sorted(occ_by_venue.items())),
            'raw_ocr_variants': sorted({t for x in v_insts for t in x['all_raw_texts']})[:15],
            'prices_by_venue': prices_by_venue,
            'revealed_samples': revealed_samples,
            'evidence': evidence_samples,
        }

    # 排序输出，保证完全确定性
    sorted_types = []
    for tid in sorted(types_map.keys()):
        t = types_map[tid]
        v_list = [t['variants'][vid] for vid in sorted(t['variants'].keys())]
        t_out = {k: v for k, v in t.items() if k != 'variants'}
        vis_icons = sorted({v['icon_type'] for v in v_list if v.get('icon_type')})
        t_out['icon_type'] = vis_icons[0] if len(vis_icons) == 1 else (','.join(vis_icons) if vis_icons else '待复核')
        t_out['variant_count'] = len(v_list)
        t_out['total_occurrences'] = sum(v['occurrence_count'] for v in v_list)
        t_out['variants'] = v_list
        sorted_types.append(t_out)

    # 统计覆盖报告
    review_by_cat = Counter(r['category'] for r in all_reviews)
    venue_coverage = {}
    for v_name in VENUES:
        v_matches = match_venues.get(v_name, 0)
        if v_matches == 0:
            continue
        v_types = {
            t['type_id'] for t in sorted_types
            if any(v_name in v['occurrences_by_venue'] for v in t['variants'])
        }
        v_variants = sum(
            1 for t in sorted_types for v in t['variants']
            if v_name in v['occurrences_by_venue']
        )
        v_reviews = sum(1 for r in all_reviews if r.get('venue') == v_name)
        venue_coverage[v_name] = {
            'matches': v_matches,
            'types': len(v_types),
            'variants': v_variants,
            'instances_by_phase': dict(sorted(venue_phase_instances[v_name].items())),
            'review_items': v_reviews,
        }

    phase_coverage = {}
    for ph in ('CLUE_PURCHASE', 'CLUE_AUCTION', 'PUBLIC_CLUE'):
        ph_types = {
            t['type_id'] for t in sorted_types
            if any(ph in v['occurrences_by_phase'] for v in t['variants'])
        }
        ph_variants = sum(
            1 for t in sorted_types for v in t['variants']
            if ph in v['occurrences_by_phase']
        )
        ph_reviews = sum(1 for r in all_reviews if r.get('phase') == ph)
        phase_coverage[ph] = {
            'instances': phase_instance_counts.get(ph, 0),
            'types': len(ph_types),
            'variants': ph_variants,
            'review_items': ph_reviews,
        }

    catalog = {
        'schema_version': SCHEMA_VERSION,
        'summary': {
            'total_matches_scanned': len(match_results),
            'total_card_instances': len(all_instances),
            'total_types': len(sorted_types),
            'total_variants': sum(t['variant_count'] for t in sorted_types),
            'confirmed_variants': sum(1 for t in sorted_types for v in t['variants'] if v['confidence'] == 'confirmed'),
            'review_variants': sum(1 for t in sorted_types for v in t['variants'] if v['confidence'] != 'confirmed'),
            'review_items_total': len(all_reviews),
            'review_items_by_category': dict(sorted(review_by_cat.items())),
            'coverage_by_venue': venue_coverage,
            'coverage_by_phase': phase_coverage,
        },
        'processed_match_dirs': sorted(set(processed_match_dirs)),
        'types': sorted_types,
    }

    review_doc = {
        'schema_version': SCHEMA_VERSION,
        'total_items': len(all_reviews),
        'counts_by_category': dict(sorted(review_by_cat.items())),
        'items': sorted(
            all_reviews,
            key=lambda r: (
                r.get('category', ''),
                r.get('match_dir', ''),
                r.get('round') if r.get('round') is not None else 99,
                r.get('phase', ''),
                r.get('slot') if r.get('slot') is not None else 99,
                r.get('variant_id', ''),
            ),
        ),
    }
    return catalog, review_doc


def format_price_summary(prices_by_venue: dict[str, Any]) -> str:
    parts = []
    for venue in ('大众场', '新贵场', '富豪场', '未知'):
        info = prices_by_venue.get(venue)
        if not info:
            continue
        sub = []
        if 'purchase' in info:
            paid = info['purchase']['paid_prices']
            if paid:
                p_str = '/'.join(f'{int(k):,}' for k in sorted(paid, key=int))
                sub.append(f'买:{p_str}')
            if info['purchase']['free_count']:
                sub.append(f"免×{info['purchase']['free_count']}")
        if 'auction' in info:
            op = info['auction']['verified_opening_prices']
            nb = info['auction']['observed_next_bids']
            if op:
                op_str = '/'.join(f'{int(k):,}' for k in sorted(op, key=int))
                sub.append(f'起拍:{op_str}')
            elif nb:
                nb_str = '/'.join(f'{int(k):,}' for k in sorted(nb, key=int)[:3])
                sub.append(f'起拍未证实(见竞价:{nb_str})')
        if 'public' in info:
            sub.append(f"公示×{info['public']['count']}")
        if sub:
            parts.append(f"{venue}({', '.join(sub)})")
    return '；'.join(parts) if parts else '—'


def render_markdown(catalog: dict[str, Any]) -> str:
    s = catalog['summary']
    lines = [
        '# 拍卖大亨已见线索卡清单与覆盖报告',
        '',
        '> 由 `scripts/extract_clue_catalog.py` 从历史对局自动提取。同一种效果归为一个类型，抽取数量、指定品质、指定品类、指定占格数等参数保留为不同变体；每条记录均追溯到实战文案与截图。',
        '',
        '## 覆盖总览',
        '',
        f"- **扫描对局数**：{s['total_matches_scanned']}",
        f"- **独立卡位出现总次数（多帧合并后）**：{s['total_card_instances']}",
        f"- **线索类型数**：{s['total_types']}",
        f"- **线索变体数**：{s['total_variants']}（已确认 {s['confirmed_variants']}，待复核 {s['review_variants']}）",
        f"- **复核队列条目数**：{s['review_items_total']}（详情见 `clue-catalog-review.json`）",
        '',
        '### 按场次覆盖',
        '',
        '| 场次 | 对局数 | 类型数 | 变体数 | 购买卡次 | 竞拍卡次 | 公示次数 | 待复核条目 |',
        '| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |',
    ]
    for v_name in VENUES:
        vc = s['coverage_by_venue'].get(v_name)
        if not vc:
            continue
        ip = vc['instances_by_phase']
        lines.append(
            f"| {v_name} | {vc['matches']} | {vc['types']} | {vc['variants']} "
            f"| {ip.get('CLUE_PURCHASE', 0)} | {ip.get('CLUE_AUCTION', 0)} "
            f"| {ip.get('PUBLIC_CLUE', 0)} | {vc['review_items']} |"
        )

    lines.extend([
        '',
        '### 按阶段覆盖',
        '',
        '| 阶段 | 独立出现次数 | 类型数 | 变体数 | 待复核条目 |',
        '| --- | ---: | ---: | ---: | ---: |',
    ])
    for ph in ('CLUE_PURCHASE', 'CLUE_AUCTION', 'PUBLIC_CLUE'):
        pc = s['coverage_by_phase'].get(ph, {})
        lines.append(
            f"| `{ph}` | {pc.get('instances', 0)} | {pc.get('types', 0)} "
            f"| {pc.get('variants', 0)} | {pc.get('review_items', 0)} |"
        )

    # 分组列出所有类型和变体
    for group_key, group_title in (('board_reveal', '一、盘面揭示类线索'), ('numeric_stat', '二、数值与统计类线索')):
        lines.extend(['', f'## {group_title}', ''])
        group_types = [t for t in catalog['types'] if t['effect_group'] == group_key]
        for t in group_types:
            meta = [f"类型 ID: `{t['type_id']}`", f"范围: `{t['scope']}`"]
            if t.get('filter'):
                meta.append(f"筛选: `{t['filter']}`")
            if t.get('revealed_attributes'):
                meta.append(f"揭示: `{', '.join(t['revealed_attributes'])}`")
            if t.get('metric'):
                meta.append(f"指标: `{t['metric']}` (`{t['unit']}`)")
            meta.append(f"图标: `{t['icon_type']}`")
            meta.append(f"总计 {t['total_occurrences']} 次")
            lines.append(f"### {t['type_name']}")
            lines.append('')
            lines.append(' · '.join(meta))
            lines.append('')
            lines.append('| 变体 ID | 规范文案 | 星级 | 出现次数（局数） | 各场价格与来源 | 状态 | 典型截图 |')
            lines.append('| --- | --- | :---: | ---: | --- | :---: | --- |')
            for v in t['variants']:
                star_str = f"{v['stars']}★" if v['stars'] else '待复核'
                price_str = format_price_summary(v['prices_by_venue'])
                ev = v['evidence'][0] if v['evidence'] else None
                if ev and ev.get('image'):
                    img_path = Path(ev['image'])
                    img_label = f"{ev['match_dir'][:15]}/{img_path.name}"
                    img_url = img_path.as_uri()
                    img_cell = f"[{img_label}]({img_url})"
                else:
                    img_cell = '—'
                lines.append(
                    f"| `{v['variant_id']}` | {v['canonical_text']} | {star_str} "
                    f"| {v['occurrence_count']}（{v['match_count']}局） | {price_str} "
                    f"| `{v['confidence']}` | {img_cell} |"
                )
            lines.append('')

    return '\n'.join(lines).rstrip() + '\n'


def merge_incremental_results(
    existing_catalog: dict[str, Any],
    new_matches: list[dict[str, Any]],
    matches_dir: Path,
    skip_images: bool,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """增量模式：读取已有目录已处理的对局，仅处理新目录，若原目录仍在盘上则重算以保一致性；
    若仅传入新对局目录，则将新变体与统计合并进已有清单。"""
    already = set(existing_catalog.get('processed_match_dirs') or [])
    fresh = [m for m in new_matches if m['match_dir'] not in already]
    if not fresh:
        # 无新对局，保持已有清单不变
        return existing_catalog, {
            'schema_version': SCHEMA_VERSION,
            'total_items': existing_catalog['summary'].get('review_items_total', 0),
            'counts_by_category': existing_catalog['summary'].get('review_items_by_category', {}),
            'items': [],
        }

    # 若新目录与旧目录在同一 matches_dir 下，全量重算即可保证 100% 确定性；
    # 若是独立批次目录，则将新提取的目录与已有目录结构合并。
    new_cat, new_rev = aggregate_catalog(fresh, skip_images=skip_images)

    merged_types: dict[str, dict[str, Any]] = {}
    for t in existing_catalog.get('types') or []:
        t_copy = {k: v for k, v in t.items() if k != 'variants'}
        t_copy['variants'] = {v['variant_id']: json.loads(json.dumps(v)) for v in t.get('variants') or []}
        merged_types[t['type_id']] = t_copy

    for t in new_cat['types']:
        tid = t['type_id']
        if tid not in merged_types:
            t_copy = {k: v for k, v in t.items() if k != 'variants'}
            t_copy['variants'] = {v['variant_id']: v for v in t['variants']}
            merged_types[tid] = t_copy
            continue
        target_t = merged_types[tid]
        for v in t['variants']:
            vid = v['variant_id']
            if vid not in target_t['variants']:
                target_t['variants'][vid] = v
            else:
                ev_old = target_t['variants'][vid]
                ev_old['occurrence_count'] += v['occurrence_count']
                ev_old['match_count'] += v['match_count']
                for k, cnt in v['occurrences_by_phase'].items():
                    ev_old['occurrences_by_phase'][k] = ev_old['occurrences_by_phase'].get(k, 0) + cnt
                for k, cnt in v['occurrences_by_venue'].items():
                    ev_old['occurrences_by_venue'][k] = ev_old['occurrences_by_venue'].get(k, 0) + cnt
                if ev_old.get('stars') is None and v.get('stars') is not None:
                    ev_old['stars'] = v['stars']
                    ev_old['stars_status'] = v['stars_status']
                    ev_old['badge_color'] = v['badge_color']
                ev_old['raw_ocr_variants'] = sorted(set(ev_old['raw_ocr_variants']) | set(v['raw_ocr_variants']))[:15]
                if len(ev_old['evidence']) < 9:
                    ev_old['evidence'].extend(v['evidence'][: 9 - len(ev_old['evidence'])])

    sorted_types = []
    for tid in sorted(merged_types.keys()):
        t = merged_types[tid]
        v_list = [t['variants'][vid] for vid in sorted(t['variants'].keys())]
        t_out = {k: v for k, v in t.items() if k != 'variants'}
        t_out['variant_count'] = len(v_list)
        t_out['total_occurrences'] = sum(v['occurrence_count'] for v in v_list)
        t_out['variants'] = v_list
        sorted_types.append(t_out)

    merged_catalog = json.loads(json.dumps(existing_catalog))
    merged_catalog['processed_match_dirs'] = sorted(already | {m['match_dir'] for m in fresh})
    merged_catalog['types'] = sorted_types
    merged_catalog['summary']['total_matches_scanned'] = len(merged_catalog['processed_match_dirs'])
    merged_catalog['summary']['total_card_instances'] += new_cat['summary']['total_card_instances']
    merged_catalog['summary']['total_types'] = len(sorted_types)
    merged_catalog['summary']['total_variants'] = sum(t['variant_count'] for t in sorted_types)
    merged_catalog['summary']['confirmed_variants'] = sum(
        1 for t in sorted_types for v in t['variants'] if v['confidence'] == 'confirmed'
    )
    merged_catalog['summary']['review_variants'] = (
        merged_catalog['summary']['total_variants'] - merged_catalog['summary']['confirmed_variants']
    )
    return merged_catalog, new_rev


def main() -> int:
    parser = argparse.ArgumentParser(description='从拍卖大亨历史对局提取线索卡清单')
    parser.add_argument('matches_dir', type=Path, help='对局目录路径（包含按局命名的子目录）')
    parser.add_argument('--output-dir', type=Path, default=Path('docs'), help='输出目录（默认 docs）')
    parser.add_argument('--incremental', action='store_true', help='增量更新已有的 clue-catalog.json')
    parser.add_argument('--skip-images', action='store_true', help='跳过截图视觉星级提取（仅用于快速测试）')
    args = parser.parse_args()

    matches_dir = args.matches_dir.resolve()
    if not matches_dir.is_dir():
        print(f'错误：对局目录不存在：{matches_dir}', file=sys.stderr)
        return 1

    output_dir = args.output_dir.resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = output_dir / 'clue-catalog.json'
    review_path = output_dir / 'clue-catalog-review.json'
    md_path = output_dir / 'clue-catalog.md'

    existing_catalog = None
    already_processed: set[str] = set()
    if args.incremental and catalog_path.exists():
        existing_catalog = json.loads(catalog_path.read_text(encoding='utf-8'))
        already_processed = set(existing_catalog.get('processed_match_dirs') or [])

    match_dirs = sorted(p for p in matches_dir.iterdir() if p.is_dir())
    if args.incremental and existing_catalog is not None:
        target_dirs = [p for p in match_dirs if p.name not in already_processed]
        results = [extract_match(p) for p in target_dirs]
        catalog, review_doc = merge_incremental_results(existing_catalog, results, matches_dir, args.skip_images)
    else:
        results = [extract_match(p) for p in match_dirs]
        catalog, review_doc = aggregate_catalog(results, skip_images=args.skip_images)

    catalog_path.write_text(json.dumps(catalog, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    review_path.write_text(json.dumps(review_doc, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    md_path.write_text(render_markdown(catalog), encoding='utf-8')

    s = catalog['summary']
    print(
        f"完成：扫描 {s['total_matches_scanned']} 局，"
        f"提取 {s['total_card_instances']} 次独立出现，"
        f"{s['total_types']} 个类型，{s['total_variants']} 个变体"
        f"（已确认 {s['confirmed_variants']}，待复核 {s['review_variants']}），"
        f"复核条目 {s['review_items_total']} 条。"
    )
    print(f'输出：{catalog_path}, {md_path}, {review_path}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
