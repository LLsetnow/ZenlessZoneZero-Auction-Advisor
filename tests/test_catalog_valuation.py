from __future__ import annotations

import unittest

from auction_advisor.catalog_valuation import (
    anchor_allowed_sizes,
    classify_black_cells,
    estimate_from_board,
    role_valuation_constraints,
)
from auction_advisor.reader import confirmed_clue_facts, parse_stat


class CatalogValuationTests(unittest.TestCase):
    def test_parse_stat_extracts_extreme_and_decimal_error(self) -> None:
        hv = parse_stat('随机1件最高价值藏品的价值为500,000。', 'public')
        self.assertEqual(hv['scope'], 'extreme')
        self.assertEqual(hv['qualifier'], 'highest_value')
        self.assertEqual(hv['value'], 500000)

        hq_cells = parse_stat('随机1件最高品质藏品的占格数为4格。', 'public')
        self.assertEqual(hq_cells['scope'], 'extreme')
        self.assertEqual(hq_cells['metric'], 'item_cells')
        self.assertEqual(hq_cells['value'], 4)

        avg_dec = parse_stat('所有藏品占格每格的均价为18,532.22。', 'personal')
        self.assertAlmostEqual(avg_dec['error'], 0.005)
        avg_int = parse_stat('所有A级藏品的平均单件价值为93,050。', 'personal')
        self.assertAlmostEqual(avg_int['error'], 0.5)

        cov = confirmed_clue_facts('显示所有S级藏品的轮廓。', 'public')
        self.assertEqual(cov[0]['id'], 'rank:S:outline_revealed')
        all_q = confirmed_clue_facts('显示所有藏品的品质。', 'public')
        self.assertEqual(all_q[0]['id'], 'all:None:quality_revealed')

    def test_black_cell_classification_and_anchor_pruning(self) -> None:
        board = {
            'rows': 10,
            'columns': 12,
            'items': [
                {'row': 1, 'col': 1, 'width': 1, 'height': 1, 'quality': 'C', 'category': None, 'kind': 'outline'},
                {'row': 1, 'col': 3, 'width': 1, 'height': 1, 'quality': 'C', 'category': None, 'kind': 'outline'},
                {'row': 2, 'col': 2, 'width': 1, 'height': 1, 'quality': 'C', 'category': None, 'kind': 'outline'},
            ],
            'visible_cells': [[1, 1], [1, 3], [2, 2]],
            'occluded_cells': [],
        }
        cls = classify_black_cells(board, black_cells_are_empty=False)
        # (1, 2) is between (1, 1) and (1, 3) AND above (2, 2) -> must be occupied!
        self.assertIn((1, 2), cls['must_occupied'])
        # (10, 12) is on bottom-right edge -> edge_black
        self.assertIn((10, 12), cls['edge_black'])

        # An anchor surrounded on all 4 sides at (2, 2) can only fit 1x1
        blocked = {(1, 2), (3, 2), (2, 1), (2, 3)}
        self.assertEqual(anchor_allowed_sizes(2, 2, blocked, 10, 12), {(1, 1)})

    def test_multi_clue_lp_tightens_bounds_and_clamps_mean(self) -> None:
        facts = [
            parse_stat('所有藏品的总占格数为100格。', 'public'),
            parse_stat('所有藏品占格每格的均价为20,000。', 'personal'),
        ]
        snap = {'round': 3, 'board': {'rows': 10, 'columns': 12, 'items': []}, 'confirmed_clues': facts}
        est = estimate_from_board(snap)
        self.assertIsNotNone(est)
        self.assertEqual(est['strict_low'], 1999950)
        self.assertEqual(est['strict_high'], 2000050)
        self.assertEqual(est['average'], 2000000)
        self.assertLessEqual(est['strict_low'], est['average'])
        self.assertLessEqual(est['average'], est['strict_high'])

    def test_highest_value_extreme_clue_clips_upper_bound(self) -> None:
        board = {
            'rows': 10,
            'columns': 12,
            'items': [
                {'row': 1, 'col': 1, 'width': 2, 'height': 2, 'quality': 'S', 'category': None, 'kind': 'outline'},
            ],
            'visible_cells': [[1, 1], [1, 2], [2, 1], [2, 2]],
            'occluded_cells': [],
        }
        base = estimate_from_board({'round': 2, 'board': board, 'confirmed_clues': [parse_stat('所有藏品的总数量为1件。', 'public')]})
        clipped = estimate_from_board({
            'round': 2,
            'board': board,
            'confirmed_clues': [
                parse_stat('所有藏品的总数量为1件。', 'public'),
                parse_stat('随机1件最高价值藏品的价值为520,000。', 'public'),
            ],
        })
        self.assertIsNotNone(base)
        self.assertIsNotNone(clipped)
        self.assertFalse(clipped['conflict'])
        self.assertGreater(base['strict_high'], 520000)
        self.assertEqual(clipped['strict_low'], 520000)
        self.assertEqual(clipped['strict_high'], 520000)

    def test_role_passive_adaptations(self) -> None:
        base_board = {
            'rows': 10,
            'columns': 12,
            'items': [{'row': 1, 'col': 1, 'width': 1, 'height': 1, 'quality': 'C', 'category': None, 'kind': 'outline'}],
            'visible_cells': [[1, 1]],
            'occluded_cells': [],
        }
        # 1. 南宫羽第1回合排除珠宝饰品与收藏纪念
        nangong = role_valuation_constraints({
            'character': {'name': '南宫羽', 'skill': '贵重检测'},
            'round': 1,
            'board': base_board,
            'confirmed_clues': [],
        })
        self.assertEqual(set(nangong['revealed_categories']), {'珠宝饰品', '收藏纪念'})

        # 2. 艾莲第1回合不排除，第2回合排除收藏纪念
        ellen_r1 = role_valuation_constraints({
            'character': {'name': '艾莲', 'skill': '收藏揭示'},
            'round': 1,
            'board': base_board,
            'confirmed_clues': [],
        })
        self.assertEqual(ellen_r1['revealed_categories'], [])
        ellen_r2 = role_valuation_constraints({
            'character': {'name': '艾莲', 'skill': '收藏揭示'},
            'round': 2,
            'board': base_board,
            'confirmed_clues': [],
        })
        self.assertEqual(ellen_r2['revealed_categories'], ['收藏纪念'])

        # 3. 蕾米埃尔第4回合品质全显 -> 纯黑格为空；但提前终拍时不生效
        rem_r4 = role_valuation_constraints({
            'character': {'name': '蕾米埃尔', 'skill': '品质全显'},
            'round': 4,
            'early_final': False,
            'board': base_board,
            'confirmed_clues': [],
        })
        self.assertTrue(rem_r4['black_cells_are_empty'])
        rem_early = role_valuation_constraints({
            'character': {'name': '蕾米埃尔', 'skill': '品质全显'},
            'round': 4,
            'early_final': True,
            'board': base_board,
            'confirmed_clues': [],
        })
        self.assertFalse(rem_early['black_cells_are_empty'])

        # 4. 卡芙卡 Z 级件数为 0 -> 全局排除 Z 级在件数约束下大幅压低上限（Z 单件最高 400 万 vs S 单件最高 180 万）
        count_fact = parse_stat('所有藏品的总数量为10件。', 'public')
        est_with_z = estimate_from_board({
            'character': {'name': '卡芙卡', 'skill': 'Z级检测'},
            'round': 1,
            'board': base_board,
            'confirmed_clues': [count_fact],
        })
        est_no_z = estimate_from_board({
            'character': {'name': '卡芙卡', 'skill': 'Z级检测'},
            'round': 1,
            'board': base_board,
            'confirmed_clues': [count_fact, parse_stat('所有Z级藏品的总数量为0件。', 'personal')],
        })
        self.assertIn('Z', est_no_z['role_constraints']['excluded_ranks'])
        self.assertLess(est_no_z['strict_high'], est_with_z['strict_high'])

    def test_conflicting_clues_trigger_graceful_fallback(self) -> None:
        board = {
            'rows': 10,
            'columns': 12,
            'items': [{'row': 1, 'col': 1, 'width': 2, 'height': 2, 'quality': 'S', 'category': None, 'kind': 'outline'}],
            'visible_cells': [[1, 1], [1, 2], [2, 1], [2, 2]],
            'occluded_cells': [],
        }
        # 故意注入矛盾线索：S 级总数量 0 但盘面上已有 1 件 S 级
        est = estimate_from_board({
            'round': 2,
            'board': board,
            'confirmed_clues': [
                parse_stat('所有藏品的总价值为10。', 'public'),
            ],
        })
        self.assertIsNotNone(est)
        self.assertTrue(est['conflict'])
        self.assertLessEqual(est['strict_low'], est['average'])
        self.assertLessEqual(est['average'], est['strict_high'])

    def test_match_memory_reuses_valuation_cache_until_clue_or_board_changes(self) -> None:
        from unittest.mock import patch
        from auction_advisor import advice

        limits = {'max_clue_bid': 10000, 'max_final_bid': 1500000, 'min_profit': 50000, 'risk_reserve': 50000}
        board1 = {
            'rows': 10, 'columns': 12,
            'items': [{'row': 1, 'col': 1, 'width': 1, 'height': 1, 'quality': 'C', 'category': None, 'kind': 'outline'}],
            'visible_cells': [[1, 1]], 'occluded_cells': [],
        }
        board2 = {
            'rows': 10, 'columns': 12,
            'items': [
                {'row': 1, 'col': 1, 'width': 1, 'height': 1, 'quality': 'C', 'category': None, 'kind': 'outline'},
                {'row': 1, 'col': 2, 'width': 1, 'height': 1, 'quality': 'B', 'category': None, 'kind': 'outline'},
            ],
            'visible_cells': [[1, 1], [1, 2]], 'occluded_cells': [],
        }
        mem = advice.MatchMemory()
        with patch.object(advice, 'estimate_from_board', wraps=advice.estimate_from_board) as mocked:
            # 1. 首帧计算一次
            s1 = mem.update({'phase': 'CLUE_PURCHASE', 'round': 1, 'seconds_left': 25, 'balance': 1000000, 'board': board1}, limits)
            self.assertEqual(mocked.call_count, 1)
            # 2. 倒计时与余额变化但盘面/线索未变 -> 复用缓存，不重算
            s2 = mem.update({'phase': 'CLUE_PURCHASE', 'round': 1, 'seconds_left': 20, 'balance': 997000, 'board': board1}, limits)
            self.assertEqual(mocked.call_count, 1)
            self.assertEqual(s1['independent_valuation'], s2['independent_valuation'])
            # 3. 新增线索 -> 触发重算
            mem.update({'phase': 'PUBLIC_CLUE', 'round': 1, 'seconds_left': 15, 'board': board1,
                        'new_clues': [parse_stat('所有C级藏品的总数量为5件。', 'public')]}, limits)
            self.assertEqual(mocked.call_count, 2)
            # 4. 盘面新增藏品 -> 触发重算
            mem.update({'phase': 'PUBLIC_CLUE', 'round': 1, 'seconds_left': 14, 'board': board2}, limits)
            self.assertEqual(mocked.call_count, 3)
            # 5. 跨局重置 -> 清空缓存，新局重新计算
            mem.update({'phase': 'LOBBY', 'entry_fee': 0}, limits)
            mem.update({'phase': 'CLUE_PURCHASE', 'round': 1, 'seconds_left': 25, 'board': board1}, limits)
            self.assertEqual(mocked.call_count, 4)

    def test_observed_s_rank_plus_highest_quality_6_cells_raises_lower_bound(self) -> None:
        # 复现截图场景：盘面已见 3 个黄色 S 级（2格、4格、2格，均不是 6 格），且拿到「随机1件最高品质藏品的占格数为6格」
        board = {
            'rows': 10,
            'columns': 12,
            'items': [
                {'row': 4, 'col': 1, 'width': 1, 'height': 2, 'quality': 'S', 'category': None, 'kind': 'outline'},
                {'row': 8, 'col': 9, 'width': 2, 'height': 2, 'quality': 'S', 'category': '工业物资', 'kind': 'outline'},
                {'row': 8, 'col': 11, 'width': 2, 'height': 1, 'quality': 'S', 'category': None, 'kind': 'outline'},
            ],
            'visible_cells': [[4, 1], [5, 1], [8, 9], [8, 10], [9, 9], [9, 10], [8, 11], [8, 12]],
            'occluded_cells': [],
        }
        base = estimate_from_board({'round': 2, 'board': board, 'confirmed_clues': []})
        with_clue = estimate_from_board({
            'round': 2,
            'board': board,
            'confirmed_clues': [parse_stat('随机1件最高品质藏品的占格数为6格。', 'personal')],
        })
        self.assertIsNotNone(base)
        self.assertIsNotNone(with_clue)
        # 必有至少 1 件未知 S/Z 级 6 格藏品（S 级 6 格最低价 50,000），下限至少提升 50,000
        self.assertGreaterEqual(with_clue['strict_low'] - base['strict_low'], 50000)
        # 仅补 1 件 6 格 S/Z 级，上限增量不超过单件最高 4,000,000，不出现黑格爆炸
        self.assertLessEqual(with_clue['strict_high'] - base['strict_high'], 4000000)


if __name__ == '__main__':
    unittest.main()
