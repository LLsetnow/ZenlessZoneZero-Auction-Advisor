from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from auction_advisor.advice import (
    bid_basis_text,
    can_take_clue,
    final_bid_cap,
    prepare_policy,
    reference_target,
    select_auction_clue,
)
from auction_advisor.automation import AuctionCycle
from auction_advisor.hybrid_policy import hybrid_assessment, hybrid_clue_evaluation, hybrid_final_bid_decision
from auction_advisor.settings import DEFAULTS, config_for, save_setting


class TestHybridPolicy(unittest.TestCase):
    def test_hybrid_assessment_uses_venue_weights(self) -> None:
        snapshot = {
            'venue': '富豪场',
            'valuation_source': 'hybrid',
            'valuation_ratio': 50.0,
            'early_final': True,
            'balance': 15_000_000,
            'spent_this_match': 120_000,
            'limits': {'max_final_bid': None, 'min_profit': 0, 'risk_reserve': 50_000},
            'ui_reference': {'low': 2_500_000, 'high': 7_500_000},
            'independent_valuation': {'low': 2_000_000, 'average': 5_500_000, 'high': 8_000_000, 'complete': True, 'source': 'catalog'},
            'board': {'visible_cells': [[0, 0]] * 48},
        }
        assessed = hybrid_assessment(snapshot)
        self.assertIsNotNone(assessed)
        assert assessed is not None
        self.assertEqual(assessed['venue'], '富豪场')
        self.assertFalse(assessed['exact_override'])
        self.assertTrue(assessed['adaptive'])
        self.assertIsNotNone(assessed['beta_key'])
        self.assertGreaterEqual(assessed['predicted_value'], 2_000_000)
        self.assertGreaterEqual(assessed['target_budget'], 2_000_000)
        self.assertEqual(reference_target(snapshot), assessed['target_budget'])
        self.assertEqual(final_bid_cap(snapshot), assessed['target_budget'] - 120_000 - 50_000)
        self.assertIn('混合模型（富豪场', bid_basis_text(snapshot))
        self.assertIn('自适应', bid_basis_text(snapshot))

    def test_symbolic_exact_total_overrides_regression(self) -> None:
        snapshot = {
            'venue': '富豪场',
            'valuation_source': 'hybrid',
            'local_valuation': {'low': 6_000_000, 'high': 6_000_000, 'basis': '全仓总价值'},
            'ui_reference': {'low': 2_000_000, 'high': 9_000_000},
        }
        assessed = hybrid_assessment(snapshot)
        self.assertIsNotNone(assessed)
        assert assessed is not None
        self.assertTrue(assessed['exact_override'])
        self.assertEqual(assessed['predicted_value'], 6_000_000)
        self.assertEqual(assessed['target_budget'], 6_000_000)

    def test_high_strict_floor_is_never_discounted_below_ind_low(self) -> None:
        snapshot = {
            'venue': '富豪场',
            'valuation_source': 'hybrid',
            'independent_valuation': {'low': 9_303_674, 'average': 9_303_674, 'high': 12_000_000, 'complete': True, 'source': 'catalog'},
        }
        assessed = hybrid_assessment(snapshot)
        self.assertIsNotNone(assessed)
        assert assessed is not None
        self.assertGreaterEqual(assessed['target_budget'], 9_303_674)

    def test_settings_accepts_hybrid_valuation_source(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            save_setting(data_dir / 'settings.yml', 'valuation_source', 'hybrid')
            save_setting(data_dir / 'settings.yml', 'decision_mode', 'hybrid_rl')
            cfg = config_for(data_dir)
            self.assertEqual(cfg['valuation_source'], 'hybrid')
            self.assertEqual(cfg['decision_mode'], 'hybrid_rl')
            self.assertFalse(cfg['deepseek_enabled'])

    def test_hybrid_rl_clue_purchase_and_auction_decisions(self) -> None:
        # 买线索阶段：高分卡允许购买，0分/低分高价卡被过滤
        buy_snap = {
            'venue': '富豪场',
            'phase': 'CLUE_PURCHASE',
            'round': 1,
            'decision_mode': 'hybrid_rl',
            'valuation_source': 'mixed',
            'balance': 5_000_000,
            'character': {'name': '叶瞬光'},
            'confirmed_clues': [],
            'limits': {'max_clue_bid': None, 'max_clue_bids': {'富豪场': 20000}},
            'clue_candidates': [
                {'slot': 1, 'description': '随机显示1件最高价值的藏品的完整信息。', 'price': 6000, 'available': True},
                {'slot': 2, 'description': '随机显示1件藏品的轮廓。', 'price': 18000, 'available': True},
            ],
        }
        prepare_policy(buy_snap)
        c1, c2 = buy_snap['clue_candidates']
        self.assertTrue(can_take_clue(buy_snap, c1, 'price'))
        self.assertFalse(can_take_clue(buy_snap, c2, 'price'))
        self.assertLessEqual(c1['clue_cap'], 20000)

        # 竞拍线索阶段：选择效用最高且在 RL 上限内的卡片
        auc_snap = {
            'venue': '富豪场',
            'phase': 'CLUE_AUCTION',
            'round': 2,
            'decision_mode': 'hybrid_rl',
            'valuation_source': 'mixed',
            'balance': 5_000_000,
            'character': {'name': '叶瞬光'},
            'confirmed_clues': [],
            'limits': {'max_clue_bid': None, 'max_clue_bids': {}},
            'clue_candidates': [
                {'slot': 1, 'description': '随机显示1件最高价值的藏品的完整信息。', 'opening_price': 6000, 'next_bid': 12000, 'available': True},
                {'slot': 2, 'description': '随机显示1件藏品的品质。', 'opening_price': 6000, 'next_bid': 18000, 'available': True},
            ],
        }
        prepare_policy(auc_snap)
        picked = select_auction_clue(auc_snap)
        self.assertIsNotNone(picked)
        assert picked is not None
        self.assertEqual(picked[0]['slot'], 1)

        # 竞拍线索被反超后（outbid_self=True，next_bid=2x 起拍价）仍应能跟价
        followup_snap = {
            'venue': '富豪场',
            'phase': 'CLUE_AUCTION',
            'round': 1,
            'decision_mode': 'hybrid_rl',
            'valuation_source': 'mixed',
            'balance': 5_000_000,
            'character': {'name': '叶瞬光'},
            'confirmed_clues': [{'id': f'c{i}'} for i in range(6)],
            'limits': {'max_clue_bid': None, 'max_clue_bids': {'富豪场': 20000}},
            'clue_candidates': [
                {'slot': 3, 'description': '随机显示3件藏品的完整信息。', 'opening_price': 4000, 'next_bid': 8000, 'outbid_self': True, 'available': True},
            ],
        }
        prepare_policy(followup_snap)
        picked_follow = select_auction_clue(followup_snap)
        self.assertIsNotNone(picked_follow)
        assert picked_follow is not None
        self.assertEqual(picked_follow[0]['slot'], 3)
        self.assertGreaterEqual(picked_follow[0]['clue_cap'], 12000)
        self.assertLessEqual(picked_follow[0]['clue_cap'], 20000)

        # decision_mode == 'hybrid_rl' 时终拍也自动启用混合模型
        final_snap = {
            'venue': '富豪场',
            'decision_mode': 'hybrid_rl',
            'valuation_source': 'mixed',
            'independent_valuation': {'low': 3_000_000, 'average': 6_000_000, 'high': 9_000_000, 'complete': True, 'source': 'catalog'},
        }
        self.assertIn('混合模型（富豪场', bid_basis_text(final_snap))

    def test_keep_diamond_loot_setting_and_automation_behavior(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            self.assertFalse(config_for(data_dir)['keep_diamond_loot'])
            save_setting(data_dir / 'settings.yml', 'keep_diamond_loot', True)
            self.assertTrue(config_for(data_dir)['keep_diamond_loot'])

        raw = {
            'phase': 'LOOT_SELECTION',
            'next': True,
            'confirm_label': '带出下一步',
            'loot': [{'row': 1, 'col': 1, 'diamond': True, 'selected': False, 'point': (572, 530)}],
        }
        snapshot = {'phase': 'LOOT_SELECTION', 'match_id': 'm1', 'round': 4, 'seconds_left': 10}
        advice = {'action': 'WAIT'}

        keep_cycle = AuctionCycle(DEFAULTS | {'keep_diamond_loot': True})
        step_keep = keep_cycle.command(raw, snapshot, advice, 100.0)
        self.assertIsNotNone(step_keep)
        assert step_keep is not None
        self.assertEqual(step_keep.name, '选中钻石角标藏品')

        sell_cycle = AuctionCycle(DEFAULTS | {'keep_diamond_loot': False})
        step_sell = sell_cycle.command(raw, snapshot, advice, 100.0)
        self.assertIsNotNone(step_sell)
        assert step_sell is not None
        self.assertEqual(step_sell.name, '带出下一步')

    def test_step5_dynamic_rl_final_strategy_and_setting(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            data_dir = Path(tmp)
            save_setting(data_dir / 'settings.yml', 'final_bid_strategy', 'dynamic_rl')
            self.assertEqual(config_for(data_dir)['final_bid_strategy'], 'dynamic_rl')

        # 富豪场最后 2 秒大漏（cap 远大于 minimum），应触发终盘跳价且绝不超过 cap
        snap = {
            'venue': '富豪场',
            'phase': 'FINAL_AUCTION',
            'seconds_left': 2,
            'final_bid_strategy': 'dynamic_rl',
            'final_auction': {'remaining_bids': 4, 'minimum_bid': 4_000_000, 'highest_bid': 3_500_000, 'step': 500_000},
            'independent_valuation': {'low': 5_000_000, 'average': 8_000_000, 'high': 10_000_000, 'complete': True, 'source': 'catalog'},
        }
        dec = hybrid_final_bid_decision(snap, cap=6_500_000, minimum=4_000_000, step=500_000, highest_bid=3_500_000)
        self.assertEqual(dec['action'], 'BID_FINAL')
        self.assertGreater(dec['amount'], 4_000_000)
        self.assertLessEqual(dec['amount'], 6_500_000)

        # 剩余 8~10 秒时也必须保留次数等待最后 <=5 秒（绝不在 8 秒提前烧次数）
        for sec in (8, 10):
            snap_early = snap | {'seconds_left': sec}
            dec_early = hybrid_final_bid_decision(snap_early, cap=6_500_000, minimum=4_000_000, step=500_000, highest_bid=1_500_000)
            self.assertEqual(dec_early['action'], 'WAIT')

        # 仅剩 2 次出价且距离上限仍有大空间（>=3步）时触发保次数跳价
        snap_low_rem = snap | {'seconds_left': 5, 'final_auction': {'remaining_bids': 2, 'minimum_bid': 3_100_000, 'highest_bid': 2_600_000, 'step': 500_000}}
        dec_jump = hybrid_final_bid_decision(snap_low_rem, cap=8_100_000, minimum=3_100_000, step=500_000, highest_bid=2_600_000)
        self.assertEqual(dec_jump['action'], 'BID_FINAL')
        self.assertGreaterEqual(dec_jump['amount'], 4_100_000)
        self.assertLessEqual(dec_jump['amount'], 8_100_000)

    def test_round4_does_not_waste_fee_on_early_auction(self) -> None:
        from auction_advisor.advice import local_advice

        snap = {
            'request_id': 'req1',
            'phase': 'PUBLIC_CLUE',
            'round': 4,
            'decision_mode': 'hybrid_rl',
            'allowed_actions': ['WAIT', 'CONTINUE', 'EARLY_AUCTION'],
            'early_auction': {'available': True, 'fee': 100_000, 'starting_bid': 2_000_000},
            'local_valuation': None,
            'independent_valuation': None,
        }
        adv = local_advice(snap)
        self.assertEqual(adv['action'], 'CONTINUE')

    def test_final_bid_too_low_dialog_clicks_confirm_without_resetting_match(self) -> None:
        from auction_advisor.advice import MatchMemory
        from auction_advisor.app import concise_hud_action

        mem = MatchMemory()
        mem.update({'phase': 'CLUE_PURCHASE', 'round': 4, 'balance': 5_000_000, 'ui_spent': 20_000}, {'max_clue_bid': None, 'max_final_bid': None, 'min_profit': 0, 'risk_reserve': 50_000})
        mid = mem.match_id
        snap = mem.update({'phase': 'FINAL_BID_TOO_LOW', 'round': 4, 'confirm': (980, 658)}, {'max_clue_bid': None, 'max_final_bid': None, 'min_profit': 0, 'risk_reserve': 50_000})
        self.assertEqual(snap['match_id'], mid)
        self.assertEqual(concise_hud_action(snap), '确认出价过低')

        cycle = AuctionCycle(DEFAULTS)
        cmd = cycle.command({'phase': 'FINAL_BID_TOO_LOW', 'confirm': (980, 658)}, snap, {'action': 'WAIT'}, 10.0)
        self.assertIsNotNone(cmd)
        assert cmd is not None
        self.assertEqual(cmd.name, '确认出价过低提示')
        self.assertEqual(cmd.point, (980, 658))

    def test_entry_compendium_helpers(self) -> None:
        from types import SimpleNamespace
        from one_dragon.base.geometry.point import Point
        from auction_advisor.entry import count_compendium_tabs, find_combat_tab, is_combat_page

        tabs = [
            SimpleNamespace(data='日常', center=Point(900, 170)),
            SimpleNamespace(data='作战', center=Point(1350, 170)),
            SimpleNamespace(data='战术', center=Point(1520, 170)),
        ]
        cats = [SimpleNamespace(data='周期征讨', center=Point(300, 320))]
        self.assertEqual(count_compendium_tabs(tabs), 3)
        tab_pt = find_combat_tab(tabs)
        self.assertIsNotNone(tab_pt)
        assert tab_pt is not None
        self.assertEqual((tab_pt.x, tab_pt.y), (1350, 170))
        self.assertTrue(is_combat_page(tabs, cats))

    def test_concise_hud_action_labels(self) -> None:
        from auction_advisor.app import concise_hud_action
        from auction_advisor.automation import Command, FinalSubmission

        self.assertEqual(concise_hud_action({'phase': 'MATCHING'}), '匹配中')
        self.assertEqual(concise_hud_action({'phase': 'CLUE_PURCHASE', 'round': 2}, {'action': 'BUY_CLUE'}), 'R2 买线索')
        self.assertEqual(
            concise_hud_action({'phase': 'FINAL_AUCTION', 'seconds_left': 3, 'final_auction': {}}, {'action': 'BID_FINAL', 'amount': 5_500_000}),
            '终拍出价 550w',
        )
        cmd = Command(
            '最低出价', (0, 0), ('m', 4, 'FINAL_AUCTION', '提交终拍出价'),
            final_bid=FinalSubmission(5_500_000, 5_000_000, 500_000, 4, True),
        )
        self.assertEqual(concise_hud_action({'phase': 'FINAL_AUCTION'}, None, cmd), '终拍出价 550w')
        self.assertEqual(
            concise_hud_action({'phase': 'FINAL_AUCTION', 'final_auction': {'is_leading': True}}),
            '终拍领先',
        )


if __name__ == '__main__':
    unittest.main()
