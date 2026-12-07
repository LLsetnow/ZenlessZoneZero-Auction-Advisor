from __future__ import annotations

import unittest

from auction_advisor.advice import MatchMemory, local_advice
from auction_advisor.reader import parse_stat
from auction_advisor.yeshunguang import yeshunguang_context


LIMITS = {'max_clue_bid': 20000, 'max_final_bid': 1500000, 'min_profit': 50000, 'risk_reserve': 50000}


def ysg_board() -> dict:
    """模拟叶瞬光第 2 回合已整类揭示 工业物资(5件) 与 珠宝饰品(3件) 的盘面。"""
    items = []
    for i in range(5):
        items.append({'row': 1, 'col': i + 1, 'width': 1, 'height': 1, 'quality': 'B', 'category': '工业物资', 'kind': 'outline'})
    for i in range(3):
        items.append({'row': 2, 'col': i + 1, 'width': 1, 'height': 1, 'quality': 'A', 'category': '珠宝饰品', 'kind': 'outline'})
    # 随机抽到的 1 件战术装备，不应被误判为整类揭示（第 2 回合技能上限 2 类）
    items.append({'row': 3, 'col': 1, 'width': 1, 'height': 1, 'quality': 'C', 'category': '战术装备', 'kind': 'outline'})
    return {
        'rows': 10,
        'columns': 12,
        'items': items,
        'visible_cells': [[it['row'], it['col']] for it in items],
        'occluded_cells': [],
    }


class YeShunguangStrategyTests(unittest.TestCase):
    def test_context_infers_skill_categories_and_keep_rounds(self) -> None:
        snap = {
            'character': {'name': '叶瞬光', 'skill': '品类揭示'},
            'round': 2,
            'board': ysg_board(),
            'confirmed_clues': [],
        }
        ctx = yeshunguang_context(snap)
        self.assertIsNotNone(ctx)
        self.assertEqual(set(ctx['skill_categories']), {'工业物资', '珠宝饰品'})
        self.assertNotIn('战术装备', ctx['categories_revealed'])
        self.assertEqual(ctx['category_counts']['工业物资'], 5)
        self.assertTrue(ctx['keep_rounds'])

        ctx_r3 = yeshunguang_context(snap | {'round': 3})
        self.assertFalse(ctx_r3['keep_rounds'])

    def test_prefers_revealed_category_avg_over_duplicate_outline_and_unrevealed_avg(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '新贵场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, LIMITS)
        cards = [
            {'slot': 1, 'price': 3000, 'available': True, 'description': '显示工业物资藏品的轮廓。'},
            {'slot': 2, 'price': 3000, 'available': True, 'description': '战术装备类藏品的平均单件价值为？'},
            {'slot': 3, 'price': 3000, 'available': True, 'description': '工业物资藏品的平均单件价值为？'},
        ]
        snap = state.update({
            'phase': 'CLUE_PURCHASE', 'round': 2, 'seconds_left': 20, 'remaining_purchases': 1,
            'balance': 3000000, 'board': ysg_board(), 'clue_candidates': cards,
        }, LIMITS)
        self.assertIn('yeshunguang', snap)
        # 卡 1 重复轮廓 0 分；卡 2 未揭示品类均价降权；卡 3 已揭示 5 件工业物资均价直接锁价，必选卡 3！
        self.assertEqual(snap['clue_candidates'][0]['information_score'], 0)
        self.assertGreater(snap['clue_candidates'][2]['information_score'], snap['clue_candidates'][1]['information_score'])
        advice = local_advice(snap)
        self.assertEqual(advice['action'], 'BUY_CLUE')
        self.assertEqual(advice['clue_slot'], 3)

    def test_skips_low_value_and_duplicate_cards_to_save_coins(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '新贵场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, LIMITS)
        cards = [
            {'slot': 1, 'price': 3000, 'available': True, 'description': '显示工业物资藏品的轮廓。'},
            {'slot': 2, 'price': 3000, 'available': True, 'description': '随机显示1件藏品的品类。'},
            {'slot': 3, 'price': 3000, 'available': True, 'description': '所有C级藏品的总数量为？件。'},
        ]
        snap = state.update({
            'phase': 'CLUE_PURCHASE', 'round': 2, 'seconds_left': 20, 'remaining_purchases': 1,
            'balance': 3000000, 'board': ysg_board(), 'clue_candidates': cards, 'continue_button': True,
        }, LIMITS)
        advice = local_advice(snap)
        self.assertEqual(advice['action'], 'CONTINUE')
        self.assertIn('叶瞬光', advice['reason'])

    def test_blocks_early_auction_before_round_3(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '新贵场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, LIMITS)
        snap = state.update({
            'phase': 'PUBLIC_CLUE', 'round': 2, 'seconds_left': 15, 'balance': 3000000, 'ui_spent': 50000,
            'board': ysg_board(), 'continue_button': True,
            'ui_reference': {'low': 1000000, 'high': 2000000},
            'early_auction': {'available': True, 'fee': 50000, 'starting_bid': 100000},
        }, LIMITS)
        self.assertNotIn('EARLY_AUCTION', snap['allowed_actions'])

    def test_unrevealed_category_total_value_beats_random_small_sample(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '新贵场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, LIMITS)
        cards = [
            {'slot': 1, 'next_bid': 2600, 'opening_price': 2600, 'available': True, 'status': '竞价',
             'description': '收藏纪念类藏品的总价值为？'},
            {'slot': 2, 'next_bid': 1400, 'opening_price': 1400, 'available': True, 'status': '竞价',
             'description': '随机显示2件藏品的轮廓。'},
        ]
        snap = state.update({
            'phase': 'CLUE_AUCTION', 'round': 2, 'seconds_left': 15, 'balance': 3000000,
            'board': ysg_board(), 'clue_candidates': cards,
        }, LIMITS)
        advice = local_advice(snap)
        self.assertEqual(advice['action'], 'BID_CLUE')
        self.assertEqual(advice['clue_slot'], 1)
        # 神卡允许 4 倍起拍价止价
        self.assertEqual(snap['clue_candidates'][0]['clue_cap'], 2600 * 4)

    def test_waits_one_frame_when_purchased_card_button_vanishes_before_quota_updates(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '富豪场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, LIMITS)
        cards_before = [
            {'slot': 1, 'price': 6000, 'available': True, 'description': '随机显示1件占格最多藏品的品质。'},
            {'slot': 2, 'price': 6000, 'available': True, 'description': '随机显示1件藏品的完整信息。'},
            {'slot': 3, 'price': 6000, 'available': True, 'description': '所有占格恰好为4格的藏品，其平均单件价值为?'},
        ]
        s1 = state.update({
            'phase': 'CLUE_PURCHASE', 'round': 1, 'seconds_left': 20, 'remaining_purchases': 1,
            'balance': 3000000, 'clue_candidates': cards_before,
        }, LIMITS)
        self.assertEqual(local_advice(s1)['action'], 'BUY_CLUE')
        self.assertEqual(local_advice(s1)['clue_slot'], 2)

        # 刚点完卡 2：卡 2 按钮先变 False，但 remaining_purchases 还没刷成 0 -> 应 WAIT 而非改推卡 3
        cards_mid = [cards_before[0], cards_before[1] | {'available': False}, cards_before[2]]
        s2 = state.update({
            'phase': 'CLUE_PURCHASE', 'round': 1, 'seconds_left': 16, 'remaining_purchases': 1,
            'balance': 2994000, 'clue_candidates': cards_mid,
        }, LIMITS)
        self.assertEqual(s2['allowed_actions'], ['WAIT'])
        self.assertEqual(local_advice(s2)['action'], 'WAIT')

        # 下一帧 remaining_purchases 刷成 0 -> CONTINUE
        cards_after = [c | {'available': False} for c in cards_before]
        s3 = state.update({
            'phase': 'CLUE_PURCHASE', 'round': 1, 'seconds_left': 16, 'remaining_purchases': 0,
            'balance': 2994000, 'clue_candidates': cards_after, 'continue_button': True,
        }, LIMITS)
        self.assertEqual(local_advice(s3)['action'], 'CONTINUE')

    def test_auction_falls_back_to_second_priority_when_first_exceeds_cap(self) -> None:
        state = MatchMemory()
        limits = LIMITS | {'max_clue_bids': {'富豪场': 10000}}
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '富豪场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, limits)
        cards = [
            # 第一优先（已揭示工业物资均价 16 分），但当前下一口 12,000 已超过富豪场上限 10,000
            {'slot': 1, 'next_bid': 12000, 'opening_price': 4000, 'available': True, 'status': '竞价',
             'description': '工业物资藏品的平均单件价值为？'},
            # 第二优先（4格均价 6 分，低于叶瞬光常规竞拍门槛 7，但作为第二优先顺延 >= 4 分应接手竞拍）
            {'slot': 2, 'next_bid': 4000, 'opening_price': 4000, 'available': True, 'status': '竞价',
             'description': '所有占格恰好为4格的藏品，其平均单件价值为?'},
            # 第三优先（低效小样本 1 分）
            {'slot': 3, 'next_bid': 2000, 'opening_price': 2000, 'available': True, 'status': '竞价',
             'description': '随机显示1件藏品的品类。'},
        ]
        snap = state.update({
            'phase': 'CLUE_AUCTION', 'round': 2, 'seconds_left': 15, 'balance': 3000000,
            'board': ysg_board(), 'clue_candidates': cards,
        }, limits)
        self.assertIn('BID_CLUE', snap['allowed_actions'])
        adv = local_advice(snap)
        self.assertEqual(adv['action'], 'BID_CLUE')
        self.assertEqual(adv['clue_slot'], 2)
        self.assertIn('转拍第二优先', adv['reason'])

    def test_venue_clue_cap_overrides_default_multiplier(self) -> None:
        state = MatchMemory()
        limits = LIMITS | {'max_clue_bids': {'富豪场': 20000}}
        state.update({'phase': 'LOBBY', 'entry_fee': 50000, 'venue': '富豪场',
                      'character': {'name': '叶瞬光', 'skill': '品类揭示'}}, limits)
        cards = [
            # 默认 2 倍止价仅为 10,000，但富豪场手动上限设为 20,000 时应允许出价到 20,000
            {'slot': 1, 'next_bid': 20000, 'opening_price': 5000, 'available': True, 'status': '竞价',
             'description': '随机显示3件藏品的完整信息。'},
            {'slot': 2, 'next_bid': 4000, 'opening_price': 4000, 'available': True, 'status': '竞价',
             'description': '随机显示2件藏品的品质。'},
        ]
        snap = state.update({
            'phase': 'CLUE_AUCTION', 'round': 2, 'seconds_left': 15, 'balance': 3000000,
            'board': ysg_board(), 'clue_candidates': cards,
        }, limits)
        self.assertEqual(snap['clue_candidates'][0]['clue_cap'], 20000)
        adv = local_advice(snap)
        self.assertEqual(adv['action'], 'BID_CLUE')
        self.assertEqual(adv['clue_slot'], 1)
        self.assertEqual(adv['amount'], 20000)
        self.assertEqual(adv['max_amount'], 20000)

    def test_final_auction_waits_until_last_5_seconds_and_skips_above_cap(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        clues = [parse_stat('所有藏品的总价值为2,000,000。', 'personal')]
        base_final = {
            'phase': 'FINAL_AUCTION', 'round': 4, 'balance': 3000000, 'ui_spent': 20000, 'new_clues': clues,
            'final_auction': {'highest_bid': 1000000, 'own_bid': 0, 'minimum_bid': 1250000,
                              'step': 250000, 'is_leading': False, 'remaining_bids': 5},
        }
        # 剩余 10 秒：即使在预算内也不出价，等待最后 5 秒
        s_wait = state.update(base_final | {'seconds_left': 10}, LIMITS)
        self.assertNotIn('BID_FINAL', s_wait['allowed_actions'])
        self.assertEqual(local_advice(s_wait)['action'], 'WAIT')

        # 剩余 5 秒且最低价 <= 预算上限：开始出价
        s_bid = state.update(base_final | {'seconds_left': 5, 'new_clues': []}, LIMITS)
        self.assertIn('BID_FINAL', s_bid['allowed_actions'])
        self.assertEqual(local_advice(s_bid)['action'], 'BID_FINAL')

        # 剩余 4 秒但最低价 > 预算上限：不出价（PASS）
        high_min = dict(base_final['final_auction'], highest_bid=1750000, minimum_bid=2000000)
        s_pass = state.update(base_final | {'seconds_left': 4, 'new_clues': [], 'final_auction': high_min}, LIMITS)
        self.assertNotIn('BID_FINAL', s_pass['allowed_actions'])
        self.assertEqual(local_advice(s_pass)['action'], 'PASS')


if __name__ == '__main__':
    unittest.main()
