from __future__ import annotations

import unittest

from auction_advisor.advice import MatchMemory, local_advice, result, valuation
from auction_advisor.deepseek import checked_advice
from auction_advisor.reader import parse_stat


LIMITS = {'max_clue_bid': 10000, 'max_final_bid': 1500000, 'min_profit': 50000, 'risk_reserve': 50000}


def final_view() -> dict:
    return {'phase': 'FINAL_AUCTION', 'seconds_left': 20, 'balance': 3000000, 'ui_spent': 20000,
            'final_auction': {'highest_bid': 1000000, 'own_bid': 0, 'minimum_bid': 1250000,
                              'step': 250000, 'is_leading': False, 'remaining_bids': 3}}


class AdviceTests(unittest.TestCase):
    def test_pair_whole_box_clues_and_validate_bid(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        stats = [parse_stat('所有藏品的总占格数为90格。', 'public'),
                 parse_stat('所有藏品占格每格的均价为18,532.22。', 'personal')]
        current = state.update(final_view() | {'new_clues': stats}, LIMITS)
        advice = local_advice(current)
        self.assertEqual(advice['action'], 'BID_FINAL')
        self.assertEqual(advice['amount'], 1250000)
        self.assertEqual(advice['max_amount'], 1500000)
        self.assertIsNotNone(checked_advice(advice, current['request_id'], current))
        self.assertIsNone(checked_advice(advice | {'amount': 1260000}, current['request_id'], current))
        self.assertIsNone(checked_advice(advice | {'max_amount': 3000000}, current['request_id'], current))
        self.assertIsNone(checked_advice(advice | {'schema_version': True}, current['request_id'], current))
        self.assertIsNone(checked_advice(advice, 'stale-request', current))

    def test_hidden_or_expired_price_is_never_actionable(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        view = final_view()
        self.assertEqual(local_advice(state.update(view, LIMITS))['action'], 'WAIT')
        self.assertEqual(local_advice(state.update(view | {'seconds_left': 1}, LIMITS))['action'], 'WAIT')
        panel = state.update({'phase': 'FINAL_AUCTION', 'panel': 'RECORD'}, LIMITS)
        self.assertEqual(panel['allowed_actions'], ['WAIT'])

    def test_final_bid_stops_at_balance_even_with_higher_valuation(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        stats = [parse_stat('所有藏品的总价值为3,000,000。', 'personal')]
        view = final_view() | {'balance': 1249999, 'new_clues': stats}
        blocked = local_advice(state.update(view, LIMITS))
        self.assertEqual(blocked['action'], 'PASS')
        self.assertIn('1,249,999', blocked['reason'])
        affordable = state.update(view | {'balance': 1250000}, LIMITS)
        self.assertEqual(affordable['final_auction']['legal_bids'], [1250000])

    def test_early_stage_marks_fourth_round_and_survives_transition(self) -> None:
        memory = MatchMemory()
        memory.update({'phase': 'CLUE_PURCHASE', 'round': 4}, LIMITS)
        stage = memory.update({'phase': 'EARLY_STAGE', 'round': 4,
                               'early_stage': {'initiator': 'other', 'seat': 3}, 'seconds_left': 15}, LIMITS)
        self.assertTrue(stage['early_final'])
        self.assertEqual(stage['allowed_actions'], ['WAIT'])
        self.assertTrue(memory.update(final_view(), LIMITS)['early_final'])
        memory.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        memory.update({'phase': 'CLUE_AUCTION', 'round': 4}, LIMITS)
        self.assertFalse(memory.update(final_view(), LIMITS)['early_final'])

    def test_estimation_does_not_double_count_overlapping_groups(self) -> None:
        facts = [parse_stat('所有Z级藏品的总价值为500,000。', 'personal'),
                 parse_stat('工业物资类藏品的总价值为300,000。', 'public'),
                 parse_stat('音像文件类藏品的总价值为280,000。', 'public')]
        value = valuation(facts)
        self.assertEqual(value['low'], 580000)
        self.assertIsNone(value['high'])

    def test_partial_clues_favor_more_information_and_exact_pairs(self) -> None:
        state = MatchMemory()
        cards = [{'slot': slot, 'price': 3000, 'available': True, 'description': description}
                 for slot, description in enumerate(('随机显示1件藏品的轮廓。',
                     '随机显示1件藏品的轮廓、品质和品类。', '音像文件类藏品的平均单件价值为？'), 1)]
        phase = {'phase': 'CLUE_PURCHASE', 'round': 3, 'seconds_left': 20, 'remaining_purchases': 1,
                 'balance': 3000000, 'clue_candidates': cards}
        self.assertEqual(local_advice(state.update(phase, LIMITS))['clue_slot'], 2)
        count = parse_stat('音像文件类藏品的总数量为6件。', 'public')
        paired = state.update(phase | {'new_clues': [count]}, LIMITS)
        self.assertEqual(local_advice(paired)['clue_slot'], 3)
        value = parse_stat('音像文件类藏品的总价值为800,000。', 'public')
        duplicate = state.update(phase | {'new_clues': [value]}, LIMITS)
        skip_duplicate = local_advice(duplicate)
        self.assertEqual(skip_duplicate['clue_slot'], 2)
        self.assertIsNone(checked_advice(skip_duplicate | {'clue_slot': 3}, duplicate['request_id'], duplicate))

    def test_complete_rank_totals_can_fix_box_value(self) -> None:
        facts = [parse_stat(f'所有{grade}级藏品的总价值为{value:,}。', 'public')
                 for grade, value in zip('ZSABC', (0, 180000, 715000, 50000, 5000))]
        estimate = valuation(facts)
        self.assertEqual((estimate['low'], estimate['high']), (950000, 950000))

    def test_price_changes_and_locked_cards(self) -> None:
        state = MatchMemory()
        slot = {'slot': 2, 'description': '所有藏品占格每格的均价为？', 'next_bid': 2600,
                'available': True, 'status': '竞价'}
        view = {'phase': 'CLUE_AUCTION', 'seconds_left': 20, 'balance': 3000000,
                'round': 2, 'clue_candidates': [slot]}
        current = state.update(view, LIMITS)
        recommendation = result(current, 'BID_CLUE', '补全仓格价。', slot=2, cap=4400, value=2600)
        self.assertIsNotNone(checked_advice(recommendation, current['request_id'], current))
        latest = state.update(view | {'clue_candidates': [slot | {'next_bid': 5200}]}, LIMITS)
        self.assertIsNone(checked_advice(recommendation, current['request_id'], latest))
        self.assertNotIn('BID_CLUE', state.update(view | {'leading_clue': 1}, LIMITS)['allowed_actions'])

    def test_final_cap_uses_configured_percentage_of_valuation_floor(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        clues = [parse_stat('所有藏品的总价值为3,000,000。', 'personal')]
        view = final_view() | {'ui_spent': 100000, 'balance': 3000000, 'new_clues': clues}
        full = state.update(view, LIMITS, valuation_ratio=100)
        half = state.update(view, LIMITS, valuation_ratio=50)
        # 3,000,000 × 比例 − 100,000 已投入 − 100,000 利润与风险预留。
        self.assertEqual(local_advice(full)['max_amount'], 1500000)
        self.assertEqual(local_advice(half)['max_amount'], 1250000)
        uncapped_limits = LIMITS | {'max_final_bid': None}
        high_ratio_state = MatchMemory()
        high_ratio_state.update({'phase': 'LOBBY', 'entry_fee': 0}, uncapped_limits)
        above_floor = high_ratio_state.update(view | {'balance': 5000000}, uncapped_limits, valuation_ratio=150)
        self.assertEqual(local_advice(above_floor)['max_amount'], 4250000)

    def test_cost_facts_are_reset_between_matches(self) -> None:
        state = MatchMemory()
        state.update({'phase': 'LOBBY', 'entry_fee': 50000}, LIMITS)
        first = state.update({'phase': 'CLUE_PURCHASE', 'round': 1, 'ui_spent': 0}, LIMITS)
        self.assertEqual(first['spent_this_match'], 50000)
        known = parse_stat('所有藏品的总数量为35件。', 'public')
        later = state.update(final_view() | {'new_clues': [known]}, LIMITS)
        self.assertEqual(later['spent_this_match'], 70000)
        self.assertEqual(len(later['confirmed_clues']), 1)
        fresh = state.update({'phase': 'LOBBY', 'entry_fee': 0}, LIMITS)
        self.assertNotEqual(fresh['match_id'], later['match_id'])
        self.assertEqual(fresh['confirmed_clues'], [])


if __name__ == '__main__':
    unittest.main()
