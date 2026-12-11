from __future__ import annotations

import re
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Any

import cv2
import numpy as np

from .board import read_board, table_icon, templates
from .clue_results import CARD_OFFSETS, clue_panel_state
from .item_details import DETAIL_TITLE, detail_close_visible, item_key, read_candidates

if TYPE_CHECKING:
    from cv2.typing import MatLike
    from one_dragon.base.matcher.ocr.ocr_matcher import OcrMatcher


PHASES = {
    '线索购买': 'CLUE_PURCHASE', '公共线索': 'PUBLIC_CLUE',
    '线索拍卖': 'CLUE_AUCTION', '最终拍卖': 'FINAL_AUCTION', '出价阶段': 'FINAL_AUCTION',
    '抢拍阶段': 'EARLY_STAGE',
}
VENUES = ('大众场', '新贵场', '富豪场')
VENUE_X = (492, 961, 1424)
MATCH_SEAT_X = (589, 837, 1085, 1333)
CLUE_PHASES = {'CLUE_PURCHASE', 'PUBLIC_CLUE', 'CLUE_AUCTION'}
IN_MATCH = CLUE_PHASES | {'FINAL_AUCTION', 'SETTLEMENT'}
AUCTION_CLOCK = (925, 73, 991, 119)
AUCTION_BALANCE = (1562, 62, 1707, 100)
FINAL_MINIMUM_BUTTON = (1232, 1004, 1425, 1055)
FINAL_SUBMIT_BUTTON = (1535, 1003, 1762, 1055)
FINAL_RAISE_SMALL = (1396, 786, 1571, 838)
FINAL_RAISE_LARGE = (1602, 786, 1792, 838)
FINAL_LOWER = (1185, 786, 1351, 838)
SKILLS = dict(zip(
    ('妮可', '雅', '艾莲', '薇薇安', '叶瞬光', '赛维里安', '佩洛伊斯', '蕾米埃尔', '挽昼', '卡芙卡', '菲欧妮', '南宫羽'),
    ('轮廓透视', '逐级揭示', '收藏揭示', '线索窃取', '品类揭示', '额外揭示', '免费线索', '品质全显', '高阶线索', 'Z级检测', '额外线索', '贵重检测'),
))
CLUE_NUMBER = re.compile(r'(?:为|是)(\d+(?:,\d{3})*(?:\.\d+)?)[格件]?[。.]?$')
CATEGORIES = ('工业物资', '战术装备', '珠宝饰品', '音像文件', '收藏纪念', '服饰日用', '日用服饰')
CANONICAL_CATEGORIES = tuple(category for category in CATEGORIES if category != '服饰日用')
QUALITY_ORDER = 'CBASZ'


def amount(text: str) -> int | None:
    compact = re.sub(r'\s+', '', text).replace('，', ',')
    if re.fullmatch(r'\d+|\d{1,3}(?:,\d{3})+', compact):
        return int(compact.replace(',', ''))
    return None


def table_number(text: str) -> tuple[int | float, float] | None:
    compact = re.sub(r'\s+', '', text).replace('，', ',')
    plain = amount(compact)
    if plain is not None:
        return plain, 0
    match = re.fullmatch(r'(\d+(?:\.\d+)?)([KkMm])?', compact)
    if not match:
        return None
    multiplier = {'K': 1000, 'M': 1000000}.get((match[2] or '').upper(), 1)
    number = Decimal(match[1])
    value = number * multiplier
    error = Decimal(multiplier).scaleb(number.as_tuple().exponent) / 2
    return (int(value) if value == int(value) else float(value)), float(error)


def normalized_frame(frame: MatLike) -> MatLike:
    """将一条龙游戏图和带桌面窄边框的回放图统一到实机样本坐标。"""
    height, width = frame.shape[:2]
    if (width, height) == (1922, 1112):
        return frame
    if abs(width / height - 16 / 9) > 0.04:
        raise ValueError('拍卖大亨助手需要 16:9 游戏画面')
    client = cv2.resize(frame, (1920, 1080))
    return cv2.copyMakeBorder(client, 31, 1, 1, 1, cv2.BORDER_CONSTANT)


def parse_stat(text: str, source: str) -> dict[str, Any] | None:
    """只把明确的数值结果写入事实，候选描述由调用方另行保留。"""
    clean = re.sub(r'\s+', '', text).replace('，', ',').replace('：', ':')
    clean = re.sub(r'^(公共线索|个人线索|竞拍线索|抢拍线索|提前竞拍线索):', '', clean)
    highest = re.fullmatch(r'(?:本场|所有)?藏品的最高品质(?:为|是)([CBASZ])级?[。.]?', clean)
    if highest:
        return {'id': 'all:None:highest_quality', 'scope': 'all', 'source': source,
                'metric': 'highest_quality', 'value': QUALITY_ORDER.index(highest[1]) + 1, 'unit': 'quality'}
    number = CLUE_NUMBER.search(clean)
    if not number or '?' in clean or '？' in clean:
        return None
    string = number[1].replace(',', '')
    value = float(string) if '.' in string else int(string)
    decimals = len(string.split('.', 1)[1]) if '.' in string else 0
    category = next((name for name in CATEGORIES if name in clean), None)
    if category == '服饰日用':
        category = '日用服饰'
    scope = 'all'
    qualifier = None
    rank = re.search(r'([ZSABC])级', clean)
    occupied = re.search(r'占格恰好(?:为)?(\d+)格', clean)
    if '随机' in clean:
        extreme_value = re.fullmatch(r'随机1件(最高价值|最高品质|占格最多)藏品的价值(?:为|是)\d+(?:,\d{3})*[。.]?', clean)
        if extreme_value and type(value) is int:
            ext_key = {'最高价值': 'highest_value', '最高品质': 'highest_quality', '占格最多': 'max_cells'}[extreme_value[1]]
            return {'id': f'extreme:{ext_key}:item_value', 'scope': 'extreme', 'qualifier': ext_key,
                    'source': source, 'metric': 'item_value', 'value': value, 'unit': 'coin'}
        extreme_cells = re.fullmatch(r'随机1件(最高价值|最高品质|占格最多)藏品的占格数(?:为|是)\d+格?[。.]?', clean)
        if extreme_cells and type(value) is int and 1 <= value <= 12:
            ext_key = {'最高价值': 'highest_value', '最高品质': 'highest_quality', '占格最多': 'max_cells'}[extreme_cells[1]]
            return {'id': f'extreme:{ext_key}:item_cells', 'scope': 'extreme', 'qualifier': ext_key,
                    'source': source, 'metric': 'item_cells', 'value': value, 'unit': 'cell'}
        return None
    if category:
        scope, qualifier = 'category', category
    elif rank:
        scope, qualifier = 'rank', rank[1].strip()
    elif occupied:
        scope, qualifier = 'item_size', int(occupied[1])

    labels = (
        ('每格的均价', 'avg_per_cell', 'coin/cell'), ('平均单件价值', 'avg_per_item', 'coin/item'),
        ('总占格数', 'total_cells', 'cell'), ('总数量', 'count', 'item'), ('总价值', 'total_value', 'coin'),
    )
    found = next(((metric, unit) for label, metric, unit in labels if label in clean), None)
    if found is None:
        return None
    metric, unit = found
    if metric in {'total_cells', 'count', 'total_value'} and type(value) is not int:
        return None
    if metric in {'count', 'total_cells'} and value > 120:
        return None
    result = {'id': f'{scope}:{qualifier}:{metric}', 'scope': scope, 'source': source,
              'metric': metric, 'value': value, 'unit': unit}
    if metric in {'avg_per_cell', 'avg_per_item'}:
        result['error'] = float(Decimal('0.5').scaleb(-decimals))
    if qualifier is not None:
        result['qualifier'] = qualifier
    return result


def category_reveal_scope(text: str) -> tuple[str, ...]:
    """识别全仓品类或指定整类藏品的揭示范围。"""
    clean = re.sub(r'\s+', '', text).replace('：', ':')
    clean = re.sub(r'^(公共线索|个人线索|竞拍线索|抢拍线索|提前竞拍线索):', '', clean)
    if re.match(
        r'^(?:已)?(?:显示|揭示)(?:本场|本局|盲盒内)?(?:所有|全部|全仓)的?'
        r'(?:品类(?:的?(?:分布|信息))?[。.]?$|藏品的?(?:(?:轮廓|品质)[、，,和与及])*品类)', clean,
    ):
        return CANONICAL_CATEGORIES
    if not re.match(r'^(?:已)?(?:显示|揭示)', clean):
        return ()
    if not re.search(
        r'(?:品类下|类下)的?(?:全部|所有)藏品|'
        rf'(?:{"|".join(CATEGORIES)})(?:品类|类)?的?(?:全部|所有)?藏品的?(?:轮廓|品质|品类|完整信息)', clean,
    ):
        return ()
    clean = clean.replace('服饰日用', '日用服饰')
    return tuple(category for category in CANONICAL_CATEGORIES if category in clean)


def confirmed_clue_facts(text: str, source: str) -> list[dict[str, Any]]:
    if stat := parse_stat(text, source):
        return [stat]
    if '?' in text or '？' in text:
        return []
    clean = re.sub(r'\s+', '', text).replace('：', ':')
    clean = re.sub(r'^(公共线索|个人线索|竞拍线索|抢拍线索|提前竞拍线索):', '', clean)
    facts: list[dict[str, Any]] = [
        {'id': f'category:{category}:category_revealed', 'scope': 'category', 'qualifier': category,
         'source': source, 'metric': 'category_revealed', 'value': 1, 'unit': 'coverage'}
        for category in category_reveal_scope(clean)
    ]
    if re.fullmatch(r'(?:已)?(?:显示|揭示)(?:本场|本局|盲盒内)?(?:所有|全部)藏品的轮廓[。.]?', clean):
        facts.append({'id': 'all:None:outline_revealed', 'scope': 'all', 'source': source,
                      'metric': 'outline_revealed', 'value': 1, 'unit': 'coverage'})
    if re.fullmatch(r'(?:已)?(?:显示|揭示)(?:本场|本局|盲盒内)?(?:所有|全部)藏品的品质[。.]?', clean):
        facts.append({'id': 'all:None:quality_revealed', 'scope': 'all', 'source': source,
                      'metric': 'quality_revealed', 'value': 1, 'unit': 'coverage'})
    rank_outline = re.fullmatch(r'(?:已)?(?:显示|揭示)(?:所有|全部)([CBASZ])级藏品的轮廓[。.]?', clean)
    if rank_outline:
        rank = rank_outline[1]
        facts.append({'id': f'rank:{rank}:outline_revealed', 'scope': 'rank', 'qualifier': rank,
                      'source': source, 'metric': 'outline_revealed', 'value': 1, 'unit': 'coverage'})
    return facts


def portrait_feature(image: MatLike) -> np.ndarray:
    values = image.astype(np.float32).ravel()
    values -= values.mean()
    return values / max(1.0, float(np.linalg.norm(values)))


@lru_cache(maxsize=1)
def portrait_templates(path: Path) -> tuple[tuple[str, ...], np.ndarray]:
    portraits = []
    for file in sorted(path.glob('*.png')):
        name = file.stem.split('_', 1)[0]
        if name not in SKILLS:
            continue
        image = cv2.imdecode(np.frombuffer(file.read_bytes(), dtype=np.uint8), cv2.IMREAD_COLOR)
        if image is not None and image.shape == (31, 38, 3):
            portraits.append((name, portrait_feature(cv2.cvtColor(image, cv2.COLOR_BGR2RGB))))
    names = tuple(name for name, _ in portraits)
    return names, np.asarray([feature for _, feature in portraits])


class ScreenReader:
    def __init__(self, ocr: OcrMatcher, templates_path: Path, *, read_match_characters: bool = False) -> None:
        self.ocr = ocr
        self.templates_path = templates_path
        self.read_match_characters = read_match_characters

    def line(self, frame: MatLike, rect: tuple[int, int, int, int]) -> str:
        x1, y1, x2, y2 = rect
        return self.ocr.run_ocr_single_line(frame[y1:y2, x1:x2]).strip()

    def lines(self, frame: MatLike, rect: tuple[int, int, int, int]) -> list[str]:
        x1, y1, x2, y2 = rect
        result = self.ocr.run_ocr(frame[y1:y2, x1:x2])
        boxes = [(box.center.y, box.center.x, word) for word, matches in result.items() for box in matches]
        return [word for _, _, word in sorted(boxes, key=lambda box: (round(box[0] / 12), box[1]))]

    def controls(self, frame: MatLike, rect: tuple[int, int, int, int], labels: tuple[str, ...]) -> dict[str, tuple[int, int]]:
        x1, y1, x2, y2 = rect
        results = self.ocr.run_ocr(frame[y1:y2, x1:x2])
        return {text: (x1 + matches.max.center.x, y1 + matches.max.center.y)
                for word, matches in results.items() if (text := word.replace(' ', '')) in labels and matches.max}

    def read(self, rgb: MatLike) -> dict[str, Any]:
        frame = normalized_frame(rgb)
        line = self.line
        # 先按局内顶栏分类，独立识别会遮住它的面板与全屏弹窗。
        banner = line(frame, (699, 69, 890, 115))
        phase_label = line(frame, (1025, 69, 1202, 115))
        round_match = re.search(r'第\s*([1-4])\s*回合', banner)
        observation: dict[str, Any] = {'phase': 'UNCERTAIN', 'round': int(round_match[1]) if round_match else None}
        # 蒙层优先识别，底下残留上一阶段的按钮不能点击。
        middle = frame[470:675, 35:170]
        tone = np.median(middle.reshape(-1, 3), axis=0)
        if tone[1] - tone[0] > 30 and tone[2] - tone[0] > 25:
            if '抢拍者' in line(frame, (942, 484, 1086, 536)) and '终拍' in line(frame, (930, 599, 1244, 650)):
                return observation | {'phase': 'EARLY_TRANSITION'}
        if tone[0] > 120 and tone[0] - tone[2] > 35:
            banner_round = re.search(r'第\s*([1-4])\s*[/／]\s*4\s*回合', line(frame, (878, 478, 1044, 521)))
            if banner_round and '线索公示' in line(frame, (900, 633, 1020, 667)):
                return {'phase': 'ROUND_TRANSITION', 'round': int(banner_round[1])}
        if '放入研究站仓库' in line(frame, (499, 395, 815, 438)):
            loot_btn = line(frame, (1074, 841, 1186, 883))
            if '下一步' in loot_btn or '放入仓库' in loot_btn:
                return {
                    'phase': 'LOOT_SELECTION',
                    'loot': self._read_loot(frame),
                    'next': True,
                    'confirm_label': '放入仓库' if '放入仓库' in loot_btn else '带出下一步',
                }
        if '获得' in line(frame, (890, 420, 1030, 505)) and '确认' in line(frame, (900, 695, 1050, 790)):
            return {'phase': 'LOOT_CONFIRM'}
        early_dialog = self._read_early_confirm(frame)
        if early_dialog:
            return early_dialog
        bid_too_low = self._read_final_bid_too_low(frame)
        if bid_too_low:
            return bid_too_low | {'round': observation.get('round')}
        if detail_close_visible(frame) and '可能为以下藏品' in line(frame, DETAIL_TITLE).replace(' ', ''):
            observation.update(
                panel='ITEM_DETAILS',
                seconds_left=amount(line(frame, AUCTION_CLOCK)),
                board=read_board(frame, self.templates_path),
                item_detail=read_candidates(frame, lambda rect: line(frame, rect), amount, CANONICAL_CATEGORIES),
            )
            self._read_reference(frame, observation)
            return observation
        left_tab = line(frame, (1097, 74, 1205, 116)) if phase_label not in PHASES else ''
        right_tab = line(frame, (1330, 74, 1442, 116)) if '记录' in left_tab else ''
        if '表格' in right_tab and ('记录' in left_tab):
            observation['panel'] = 'TABLE' if frame[95, 1290, 0] > 120 else 'RECORD'
            observation['phase'] = PHASES.get(banner, 'UNCERTAIN')
            if observation['panel'] == 'RECORD':
                observation['new_clues'] = self._read_records(frame)
            else:
                observation['new_clues'] = self._read_table(frame)
            return observation

        phase = PHASES.get(phase_label) or PHASES.get(banner)
        if phase is not None and (round_match or phase in {'FINAL_AUCTION', 'EARLY_STAGE'}):
            observation['phase'] = phase
            self._read_auction(frame, observation)
            return observation

        result_title = line(frame, (756, 186, 1171, 252)).upper().replace(' ', '')
        box_label = line(frame, (438, 473, 610, 510))
        cost_label = line(frame, (653, 473, 809, 510))
        if (result_title.startswith('BID') and len(result_title) >= 6) or ('盲盒价值' in box_label and '获拍者花费' in cost_label):
            observation['phase'] = 'SETTLEMENT'
            winner_net = self._signed_amount(line(frame, (453, 610, 804, 649)))
            players = [line(frame, (x, 752, x + 73, 786)).upper().replace(' ', '') for x in (450, 595, 734)]
            others = {player: self._signed_amount(line(frame, (x, 790, x + 119, 827)))
                      for player, x in zip(players, (431, 572, 713)) if player in {'1P', '2P', '3P', '4P'}}
            won = True if 'WON' in result_title or set(others) == {'2P', '3P', '4P'} else False if '1P' in others else None
            own = winner_net if won else others.get('1P')
            observation['settlement'] = {
                'box_value': amount(line(frame, (424, 513, 619, 546))),
                'winner_total_cost': amount(line(frame, (639, 513, 833, 546))),
                'winner_net': winner_net, 'personal_net': own, 'won': won, 'other_net_by_seat': others,
            }
            observation['next'] = '下一步' in line(frame, (898, 894, 1019, 939))
            return observation

        if '角色选择' in line(frame, (346, 235, 472, 278)) and '确定' in line(frame, (1295, 823, 1390, 866)):
            name = line(frame, (1130, 371, 1450, 414))
            observation.update(phase='CHARACTER_SELECT', pending_character=name if name in SKILLS else None)
            observation['pending_skill'] = line(frame, (1126, 483, 1333, 518)).replace(' ', '')
            observation['character_buttons'] = {name: (x, y - 48) for name, (x, y) in self.controls(
                frame, (365, 436, 1036, 886), tuple(SKILLS)).items()}
            # 滑条只有滑块中央为持续灰亮，忽略两端三角标记。
            gray = frame[385:850, 1059:1066].min(axis=2).max(axis=1)
            thumb = np.flatnonzero(gray > 105)
            if len(thumb) >= 25:
                observation['character_scroll'] = (385 + int(thumb[0]), 385 + int(thumb[-1]))
                if thumb[0] <= 9:
                    for y in (524, 730):
                        for x in (442, 614, 785, 955):
                            label = line(frame, (x - 61, y - 17, x + 61, y + 18)).replace(' ', '')
                            if label in SKILLS:
                                observation['character_buttons'].setdefault(label, (x, y - 48))
        elif '未满足解锁条件' in line(frame, (810, 509, 1113, 554)):
            observation['phase'] = 'VENUE_LOCKED'
        elif '匹配成功' in line(frame, (823, 349, 1105, 414)):
            button = line(frame, (1040, 795, 1210, 852)).replace(' ', '')
            observation['phase'] = 'MATCH_READY' if button == '准备' else 'WAITING_FOR_START'
            if observation['phase'] == 'MATCH_READY':
                venue = line(frame, (862, 471, 1060, 518)).replace(' ', '')
                observation['ready_venue'] = venue if venue in VENUES else None
                if self.read_match_characters:
                    observation['match_characters'] = self._read_match_characters(frame)
                    if line(frame, (786, 795, 873, 852)).replace(' ', '') == '拒绝':
                        observation['reject_match'] = (826, 824)
        elif '拍卖大亨' in line(frame, (181, 55, 321, 104)):
            button = line(frame, (1667, 1036, 1800, 1085))
            if '匹配' in button or button.strip() == '取消':
                observation['phase'] = 'MATCHING' if any(word in button for word in ('匹配中', '正在匹配', '取消')) else 'LOBBY'
                fee_text = line(frame, (1380, 1040, 1595, 1084))
                observation['entry_fee'] = amount(fee_text.rsplit('/', 1)[1]) if '/' in fee_text else None
                observation['lobby_balance'] = amount(fee_text.split('/', 1)[0]) if '/' in fee_text else None
                fees = {}
                highlights = {}
                hsv = cv2.cvtColor(frame, cv2.COLOR_RGB2HSV)
                for venue, x in zip(VENUES, VENUE_X):
                    fee = amount(line(frame, (x - 2 if x == 492 else x - 75, 724, x + 101, 767)))
                    if fee is not None:
                        fees[venue] = fee
                    band = hsv[311:330, x - 160:x + 160]
                    highlights[venue] = int(((band[:, :, 0] >= 14) & (band[:, :, 0] <= 96)
                                              & (band[:, :, 1] > 160) & (band[:, :, 2] > 150)).sum())
                top = max(highlights, key=highlights.__getitem__)
                observation['venue'] = top if highlights[top] > 320 else None
                observation['venue_fees'] = fees
                skill = line(frame, (1710, 775, 1867, 816)).replace(' ', '')
                name = next((name for name, title in SKILLS.items() if title == skill), None)
                observation['character'] = {'skill': skill if name else None, 'name': name}
        elif '拍卖大亨' in line(frame, (1319, 677, 1443, 715)) and '赛季委托' in line(frame, (1477, 230, 1600, 269)):
            observation['phase'] = 'AUCTION_HUB'
        return observation

    @staticmethod
    def _signed_amount(text: str) -> int | None:
        stripped = text.strip()
        value = amount(stripped.lstrip('＋+−-'))
        return -value if value is not None and stripped.startswith(('-', '−')) else value

    def _read_early_confirm(self, frame: MatLike) -> dict[str, Any] | None:
        question = re.sub(r'\s+', '', self.line(frame, (723, 510, 1197, 556))).replace('，', ',')
        if '确认支付' not in question or '抢拍' not in question:
            return None
        payment = re.search(r'确认支付([\d,]+)', question)
        buttons = self.controls(frame, (670, 625, 1270, 769), ('确认', '确定', '取消'))
        return {'phase': 'EARLY_CONFIRM', 'payment': amount(payment[1]) if payment else None,
                'confirm': buttons.get('确认') or buttons.get('确定'), 'cancel': buttons.get('取消')}

    def read_early_confirm(self, rgb: MatLike) -> dict[str, Any] | None:
        return self._read_early_confirm(normalized_frame(rgb))

    def _read_final_bid_too_low(self, frame: MatLike) -> dict[str, Any] | None:
        msg = re.sub(r'\s+', '', self.line(frame, (700, 510, 1220, 585))).replace('，', ',')
        if '出价过低' not in msg and '重新出价' not in msg:
            return None
        buttons = self.controls(frame, (780, 610, 1160, 710), ('确定', '确认'))
        return {
            'phase': 'FINAL_BID_TOO_LOW',
            'confirm': buttons.get('确定') or buttons.get('确认') or (960, 660),
        }

    def can_inspect_item(self, rgb: MatLike, phase: str, round_id: int,
                         target: tuple[int, int, int, int, str]) -> bool:
        frame = normalized_frame(rgb)
        if detail_close_visible(frame) or PHASES.get(self.line(frame, (1025, 69, 1202, 115))) != phase:
            return False
        match = re.search(r'第\s*([1-4])\s*回合', self.line(frame, (699, 69, 890, 115)))
        if not match or int(match[1]) != round_id or (amount(self.line(frame, AUCTION_CLOCK)) or 0) < 8:
            return False
        board = read_board(frame, self.templates_path)
        return any(item['kind'] == 'outline' and item_key(item) == target for item in board['items'])

    def _read_auction(self, frame: MatLike, observation: dict[str, Any]) -> None:
        line = self.line
        phase = observation['phase']
        observation['seconds_left'] = amount(line(frame, AUCTION_CLOCK))
        observation['balance'] = amount(line(frame, AUCTION_BALANCE))
        observation['ui_spent'] = amount(line(frame, (1511, 194, 1742, 239)).replace('本局投入', ''))
        self._read_reference(frame, observation)
        observation['board'] = read_board(frame, self.templates_path)
        if phase in {'CLUE_PURCHASE', 'PUBLIC_CLUE'}:
            observation['continue_button'] = self._active_text(frame, (1597, 1005, 1712, 1050), '继续')
        rect = {'CLUE_AUCTION': (1390, 1005, 1582, 1055), 'EARLY_STAGE': (1390, 1005, 1582, 1055),
                'FINAL_AUCTION': (890, 1020, 1010, 1069)}.get(phase, (1238, 1006, 1401, 1054))
        observation['record_button'] = self._active_text(frame, rect, '线索' if phase == 'FINAL_AUCTION' else '已有线索')
        if phase in {'CLUE_PURCHASE', 'CLUE_AUCTION', 'EARLY_STAGE'}:
            confirmed, empty = clue_panel_state(frame)
            if phase != 'CLUE_PURCHASE' and observation['seconds_left'] is not None:
                if any(confirmed) and all(mark or blank for mark, blank in zip(confirmed, empty)):
                    observation['clue_auction_result'] = 'won'
                elif all(empty) and not any(confirmed):
                    observation['clue_auction_result'] = 'empty'
            if phase != 'EARLY_STAGE' or observation.get('clue_auction_result') == 'won':
                cards = self._read_cards(frame, phase, confirmed)
                observation['clue_candidates'] = cards
                source = 'personal' if phase == 'CLUE_PURCHASE' else 'auction'
                observation['new_clues'] = [
                    fact for card in cards if card['confirmed']
                    for fact in confirmed_clue_facts(card['description'], source)
                ]
        if phase in {'CLUE_PURCHASE', 'CLUE_AUCTION'}:
            quota = line(frame, (1380, 934, 1610, 978)) if phase == 'CLUE_PURCHASE' else ''
            purchases = re.search(r'(\d+)\s*[/／]\s*(\d+)', quota)
            if purchases:
                observation['remaining_purchases'] = int(purchases[2]) - int(purchases[1])
                observation['uncharged_first_round'] = int(purchases[1]) == 0
            if phase == 'CLUE_AUCTION':
                own = next((card['slot'] for card in observation['clue_candidates'] if card['leading_self']), None)
                observation['leading_clue'] = own
        if phase == 'PUBLIC_CLUE':
            text = ''.join(self.lines(frame, (1352, 280, 1797, 373)))
            observation['new_clues'] = confirmed_clue_facts(text, 'public')
            observation['public_clue'] = text
        if phase == 'FINAL_AUCTION':
            observation['final_auction'] = self._read_final(frame)
        elif phase == 'EARLY_STAGE':
            observation['early_stage'] = self._read_early_stage(frame)
        elif observation['round'] and observation['round'] >= 2:
            button = frame[1016:1070, 903:1086]
            active = (button.min(axis=2) > 195).sum() > 350
            if active and '提前竞拍' in line(frame, (902, 1020, 1083, 1069)):
                fee = amount(line(frame, (653, 1017, 808, 1068)))
                observation['early_auction'] = {'available': fee is not None and fee > 0, 'fee': fee, 'starting_bid': None}

    def _read_reference(self, frame: MatLike, observation: dict[str, Any]) -> None:
        ui = self.line(frame, (519, 199, 891, 242))
        bounds = re.split(r'[~～—–-]', ui)
        if len(bounds) == 2:
            low, high = map(amount, bounds)
            if low is not None and high is not None and high >= low:
                observation['ui_reference'] = {'low': low, 'high': high}

    def _read_early_stage(self, frame: MatLike) -> dict[str, Any]:
        seats = []
        for seat, y in enumerate((201, 371, 541, 713), 1):
            red, green, blue = cv2.split(frame[y - 17:y + 17, 180:219])
            if np.count_nonzero((red > 195) & (green > 145) & (blue < 100)) >= 180:
                seats.append(seat)
        seat = seats[0] if len(seats) == 1 else None
        restricted = '仅抢拍者可查看' in self.line(frame, (1370, 277, 1670, 325)).replace(' ', '')
        initiator = 'other' if restricted or seat in {2, 3, 4} else 'self' if seat == 1 else 'unknown'
        return {'initiator': initiator, 'seat': None if restricted and seat == 1 else seat}

    def _read_cards(self, frame: MatLike, phase: str, confirmed: list[bool]) -> list[dict[str, Any]]:
        cards = []
        for index, offset in enumerate(CARD_OFFSETS, 1):
            text = ''.join(self.lines(frame, (1352, 280 + offset, 1797, 373 + offset)))
            price = amount(self.line(frame, (1448, 425 + offset, 1567, 468 + offset)))
            button = self.line(frame, (1629, 425 + offset, 1750, 467 + offset))
            buy = phase == 'CLUE_PURCHASE'
            if buy and '免费' in button:
                price = 0
            row_y = 395 + offset
            bidders = frame[row_y - 19:row_y + 20, 1350:1633]
            red = self._red_mask(bidders)
            owner = int(red[:, :42].sum()) >= 48
            trailing = not owner and int(red[:, 42:].sum()) >= 48
            white = self._white_text(frame, (1615, 427 + offset, 1765, 462 + offset))
            badge = cv2.cvtColor(bidders[:, :42], cv2.COLOR_RGB2HSV)
            has_leader = int(((badge[:, :, 1] > 145) & (badge[:, :, 2] > 138)).sum()) >= 65
            leading_bid = self._white_amount(frame, (1395, row_y - 14, 1487, row_y + 14)) if has_leader else None
            opening = price if not has_leader else price - leading_bid if price is not None and leading_bid is not None and price > leading_bid else None
            # Description OCR may fail on stylized clue text while the price and active
            # action button are still readable. Keep the card actionable in that case;
            # the advisor can rank it with a neutral information score and refer to its slot.
            cards.append({'slot': index, 'description': text, 'price' if buy else 'next_bid': price,
                          'available': bool(not confirmed[index - 1] and price is not None and white
                                            and ('购买' if buy else '竞价') in button),
                          'confirmed': confirmed[index - 1],
                          'status': button, 'leading_self': owner and not buy, 'outbid_self': trailing and not buy,
                          'leading_bid': leading_bid if not buy else None, 'opening_price': opening if not buy else None})
        return cards

    def _read_final(self, frame: MatLike) -> dict[str, Any]:
        quote = self._read_final_quote(frame)
        amounts = [quote['highest_bid']]
        me = []
        for offset in (0, 106, 213, 320):
            if offset:
                amounts.append(amount(self.line(frame, (1548, 298 + offset, 1727, 345 + offset))))
            patch = frame[305 + offset:340 + offset, 1754:1799]
            me.append(int(self._red_mask(patch).sum()) > 115)
        highest = quote['highest_bid']
        if highest is not None and any(value is not None and value > highest for value in amounts[1:]):
            quote.update(highest_bid=None, minimum_bid=None)
        owned_row = me.index(True) if sum(me) == 1 else None
        large = self.line(frame, FINAL_RAISE_LARGE).strip()
        return quote | {'own_bid': amounts[owned_row] if owned_row is not None else None,
                        'bid_ranking': [{'rank': rank, 'amount': value, 'self': is_me if owned_row is not None else None}
                                        for rank, (value, is_me) in enumerate(zip(amounts, me), 1)],
                        'large_step': amount(large.lstrip('+＋ ')) if large.startswith(('+', '＋')) else None,
                        'small_raise_button': self._white_text(frame, FINAL_RAISE_SMALL),
                        'large_raise_button': self._white_text(frame, FINAL_RAISE_LARGE),
                        'lower_button': self._white_text(frame, FINAL_LOWER),
                        'is_leading': True if '已领先' in quote['submit_label'] else (
                            owned_row == 0 and highest > 0 if owned_row is not None and highest is not None else None)}

    def _read_final_quote(self, frame: MatLike) -> dict[str, Any]:
        highest = amount(self.line(frame, (1548, 298, 1727, 345)))
        step_text = self.line(frame, FINAL_RAISE_SMALL)
        step = amount(step_text.lstrip('+＋ ')) if step_text.startswith(('+', '＋')) else None
        count = re.search(r'(\d+)\s*$', self.line(frame, (1371, 936, 1610, 977)))
        label = self.line(frame, FINAL_SUBMIT_BUTTON).replace(' ', '')
        return {'highest_bid': highest, 'step': step, 'minimum_bid': highest + step if highest is not None and step else None,
                'pending_bid': amount(self.line(frame, (1470, 704, 1695, 749))), 'submit_label': label,
                'minimum_button': self._active_text(frame, FINAL_MINIMUM_BUTTON, '最低出价'),
                'confirm_button': label in {'出价', '确认出价'} and self._white_text(frame, FINAL_SUBMIT_BUTTON),
                'remaining_bids': int(count[1]) if count else None}

    def read_final_submission(self, rgb: MatLike) -> dict[str, Any] | None:
        """点击前复读终拍控件、当前榜首和余额。"""
        frame = normalized_frame(rgb)
        if self.line(frame, (1025, 69, 1202, 115)) != '出价阶段':
            return None
        return self._read_final_quote(frame) | {'balance': amount(self.line(frame, AUCTION_BALANCE)),
                                                'seconds_left': amount(self.line(frame, AUCTION_CLOCK))}

    @staticmethod
    def _red_mask(patch: MatLike) -> MatLike:
        r, g, b = cv2.split(patch)
        return (r > 185) & (g < 84) & (b < 85)

    @staticmethod
    def _white_text(frame: MatLike, rect: tuple[int, int, int, int]) -> bool:
        x1, y1, x2, y2 = rect
        return bool((frame[y1:y2, x1:x2].min(axis=2) > 160).sum() > 65)

    def _active_text(self, frame: MatLike, rect: tuple[int, int, int, int], word: str) -> bool:
        return self._white_text(frame, rect) and word in self.line(frame, rect).replace(' ', '')

    def _white_amount(self, frame: MatLike, rect: tuple[int, int, int, int]) -> int | None:
        x1, y1, x2, y2 = rect
        gray = np.where(frame[y1:y2, x1:x2].min(axis=2) > 175, 255, 0).astype(np.uint8)
        return amount(self.ocr.run_ocr_single_line(cv2.cvtColor(gray, cv2.COLOR_GRAY2RGB)))

    def _read_loot(self, frame: MatLike) -> list[dict[str, Any]]:
        """沿用贝果在格子左上角比对角标的做法，忽略藏品插画和背景品质色。"""
        badges = templates(self.templates_path.parent / 'loot-badges')
        items = []
        for row, y in enumerate((483, 630), 1):
            for col, x in enumerate((524, 655, 786, 917, 1048, 1179, 1310), 1):
                crop = frame[y - 16:y + 16, x - 17:x + 17]
                mask = np.where(crop.min(axis=2) > 190, 255, 0).astype(np.uint8)
                if not badges or cv2.countNonZero(mask) < 30:
                    continue
                ranked = sorted(((float(cv2.matchTemplate(mask, badge, cv2.TM_CCOEFF_NORMED).max()), name)
                                 for name, badge in badges.items()), reverse=True)
                best, name = ranked[0]
                recognized = best >= 0.78 and (len(ranked) == 1 or best - ranked[1][0] >= 0.1)
                center = frame[y + 1:y + 10, x + 77:x + 90]
                selected = np.mean(center.max(axis=2) > 98) > 0.28
                items.append({'row': row, 'col': col, 'diamond': recognized and name == 'diamond',
                              'keycard': recognized and name == 'keycard', 'selected': bool(selected),
                              'point': (x + 48, y + 47)})
        return items

    def _read_match_characters(self, frame: MatLike) -> list[str | None]:
        names, features = portrait_templates(self.templates_path.parent / 'match-portraits')
        if not names:
            return [None] * len(MATCH_SEAT_X)
        characters = []
        for x in MATCH_SEAT_X:
            # 只读取头像中间，避开左上本人标记、右上准备标记和下方玩家昵称。
            face = cv2.resize(frame[639:700, x - 38:x + 38], (38, 31), interpolation=cv2.INTER_AREA)
            scores: dict[str, float] = {}
            for name, score in zip(names, features @ portrait_feature(face)):
                scores[name] = max(scores.get(name, -1.0), float(score))
            ranked = sorted(scores, key=scores.__getitem__, reverse=True)
            best = ranked[0]
            margin = scores[best] - scores[ranked[1]] if len(ranked) > 1 else 1.0
            characters.append(best if scores[best] >= 0.82 and margin >= 0.14 else None)
        return characters

    def _read_records(self, frame: MatLike) -> list[dict[str, Any]]:
        lines = self.lines(frame, (1108, 192, 1793, 1043))
        # 一条记录会换行，把续行拼回其明确标记的来源。
        records: list[tuple[str, str]] = []
        prefixes = {'公共线索': 'public', '竞拍线索': 'auction', '个人线索': 'personal', '抢拍线索': 'early', '提前竞拍线索': 'early'}
        for text in lines:
            src = next((tag for prefix, tag in prefixes.items() if text.startswith(prefix)), None)
            if src:
                records.append((src, text))
            elif records and re.match(r'^(?:[\d，,.]|[与和及]?品类信息|[与和及]品类|藏品的|下全部藏品)', text):
                previous_src, previous_text = records[-1]
                records[-1] = (previous_src, previous_text + text)
        return [stat for src, text in records for stat in confirmed_clue_facts(text, src)]

    def _read_table(self, frame: MatLike) -> list[dict[str, Any]]:
        icons = templates(self.templates_path.parent / 'table-glyphs')
        if len(icons) < 2:
            return []
        facts = []
        for y in range(361, 969, 68):
            mask = table_icon(frame[y - 29:y + 29, 1058:1128])
            if mask is None:
                continue
            ranked = sorted(((float(np.mean(mask == icon)), name) for name, icon in icons.items()), reverse=True)
            score, name = ranked[0]
            if score < 0.84 or score - ranked[1][0] < 0.08:
                continue
            for metric, unit, (x1, x2) in (
                ('count', 'item', (1153, 1235)), ('total_value', 'coin', (1325, 1457)),
                ('avg_per_item', 'coin/item', (1512, 1638)), ('total_cells', 'cell', (1660, 1783)),
            ):
                crop = frame[y - 22:y + 22, x1:x2]
                white = np.where(crop.min(axis=2) > 155, 255, 0).astype(np.uint8)
                text = self.ocr.run_ocr_single_line(cv2.cvtColor(white, cv2.COLOR_GRAY2RGB))
                parsed = table_number(text)
                if not parsed:
                    continue
                value, error = parsed
                if unit in ('item', 'cell') and (error or value > 120):
                    continue
                facts.append({'id': f'category:{name}:{metric}', 'scope': 'category', 'qualifier': name,
                              'source': 'table', 'metric': metric, 'value': value, 'unit': unit, 'error': error})
        return facts
