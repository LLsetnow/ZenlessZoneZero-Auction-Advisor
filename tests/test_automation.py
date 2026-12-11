from __future__ import annotations

import unittest

from auction_advisor.advice import MatchMemory, local_advice
from auction_advisor.automation import AuctionCycle
from auction_advisor.settings import DEFAULTS, LIMITS


WAIT = {'action': 'WAIT', 'amount': None, 'clue_slot': None}


def settlement(net: int) -> dict:
    return {'box_value': 1000, 'winner_total_cost': 800, 'winner_net': 200, 'personal_net': net,
            'other_net_by_seat': {'1P': net, '2P': -50, '3P': -20}}


class AutomationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS | {'venue': 'follow'})
        self.snap = {'match_id': 'sample', 'round': 2}

    def step(self, phase: str, advice: dict = WAIT, now: float = 2.0, **obs: object):
        return self.cycle.command({'phase': phase, **obs}, self.snap, advice, now)

    def test_lobby_and_ready_flow(self) -> None:
        self.assertEqual(self.step('LOBBY', character={}).name, '打开角色选择')
        self.assertEqual(self.step('CHARACTER_SELECT', pending_character='叶瞬光').name, '确定角色')
        lobby = {'venue': '新贵场', 'entry_fee': 50000, 'lobby_balance': 100000, 'character': {'name': '叶瞬光'}}
        self.assertEqual(self.step('LOBBY', **lobby).name, '匹配')
        self.assertEqual(self.step('MATCH_READY').name, '准备')
        self.assertEqual(self.step('ROUND_TRANSITION').name, '通过回合提示')

    def test_any_matching_rule_declines_and_queues_again(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS | {'venue': 'follow', 'matches': 1, 'match_reject_rules': [
            {'character': '卡芙卡', 'minimum': 1}, {'character': '叶瞬光', 'minimum': 2},
        ]})
        lobby = {'venue': '新贵场', 'entry_fee': 50000, 'lobby_balance': 100000, 'character': {'name': '叶瞬光'}}
        for time, characters in (
            (2, ['叶瞬光', '雅', '卡芙卡', '妮可']),
            (6, ['叶瞬光', '叶瞬光', '雅', '妮可']),
        ):
            with self.subTest(characters=characters):
                obs = {'match_characters': characters, 'reject_match': (826, 824)}
                reject = self.step('MATCH_READY', now=time, **obs)
                self.assertEqual((reject.name, reject.point), ('拒绝匹配', (826, 824)))
                self.cycle.sent(reject, time)
                self.assertIsNone(self.step('MATCH_READY', match_characters=['雅'] * 4, now=time + 0.5,
                                            reject_match=(826, 824)))
                queue = self.step('LOBBY', now=time + 1, **lobby)
                self.assertEqual(queue.name, '匹配')
                self.cycle.sent(queue, time + 1)
                self.assertIsNone(self.step('MATCHING', now=time + 2))
        self.assertEqual(self.step('MATCH_READY', now=10, match_characters=['叶瞬光', '雅', '艾莲', '妮可']).name, '准备')
        self.assertEqual(self.cycle.count, 0)
        self.assertFalse(self.cycle.completed)

    def test_reject_requires_verified_button_and_known_characters(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS | {'match_reject_rules': [{'character': '卡芙卡', 'minimum': 1}]})
        self.assertIsNone(self.step('MATCH_READY', match_characters=[None, '叶瞬光', '雅', '妮可']))
        self.assertEqual(self.step('MATCH_READY', now=4, match_characters=[None, '叶瞬光', '雅', '妮可']).name, '准备')
        self.step('MATCHING', now=5)
        self.assertIsNone(self.step('MATCH_READY', now=6, match_characters=['卡芙卡', '叶瞬光', '雅', '妮可']))
        self.assertEqual(self.step('EARLY_TRANSITION').name, '通过抢拍提示')
        self.assertIsNone(self.step('WAITING_FOR_START'))

    def test_leading_and_outbid(self) -> None:
        card = {'slot': 3, 'next_bid': 13000, 'available': True, 'description': '随机品类完整信息'}
        offer = WAIT | {'action': 'BID_CLUE', 'clue_slot': 3, 'amount': 13000}
        self.assertIsNone(self.step('CLUE_AUCTION', offer, seconds_left=7, leading_clue=3, clue_candidates=[card]))
        first = self.step('CLUE_AUCTION', offer, seconds_left=7, leading_clue=None, clue_candidates=[card | {'outbid_self': True}])
        self.assertEqual(first.name, '竞价线索')
        self.cycle.sent(first, 2)
        self.assertIsNone(self.step('CLUE_AUCTION', offer, now=5, seconds_left=4, clue_candidates=[card]))
        offer = offer | {'amount': 15600}
        next_bid = self.step('CLUE_AUCTION', offer, now=5, seconds_left=4, clue_candidates=[card | {'next_bid': 15600}])
        self.assertEqual(next_bid.name, '竞价线索')

    def test_price_scale_and_fixed_clue_policy(self) -> None:
        offer = {'slot': 3, 'next_bid': 13000, 'opening_price': 2600, 'outbid_self': True, 'available': True,
                 'description': '随机选择1种品类，显示该品类的所有藏品的完整信息。'}
        raw = {'phase': 'CLUE_AUCTION', 'round': 2, 'seconds_left': 11, 'balance': 5000000, 'clue_candidates': [offer]}
        snapshot = MatchMemory().update(raw, LIMITS)
        self.assertEqual(local_advice(snapshot)['action'], 'PASS')
        higher = MatchMemory().update(raw | {'clue_candidates': [offer | {'next_bid': 130000, 'opening_price': 26000}]}, LIMITS)
        self.assertEqual(local_advice(higher)['action'], 'PASS')

    def test_purchase_waits_for_cards_and_buys_best_affordable_card(self) -> None:
        obs = {'phase': 'CLUE_PURCHASE', 'round': 3, 'seconds_left': 26, 'remaining_purchases': 1,
               'balance': 2100000, 'continue_button': True}
        descriptions = ('随机显示1件藏品的品质。', '随机显示6件藏品的品类。', '随机显示1件藏品的轮廓。')
        cards = [{'slot': slot, 'description': description, 'price': 3000, 'available': True}
                 for slot, description in enumerate(descriptions, 1)]
        state = MatchMemory()
        for incomplete in (obs | {'clue_candidates': []},
                           obs | {'clue_candidates': [card | {'available': False} for card in cards]}):
            with self.subTest(incomplete=incomplete):
                snapshot = state.update(incomplete, LIMITS)
                self.assertEqual(snapshot['allowed_actions'], ['WAIT'])
                self.assertEqual(local_advice(snapshot)['action'], 'WAIT')
                stale_skip = WAIT | {'action': 'CONTINUE'}
                self.assertIsNone(self.cycle.command(incomplete, snapshot, stale_skip, 10))
        ready = obs | {'clue_candidates': cards}
        snapshot = state.update(ready, LIMITS)
        buy = local_advice(snapshot)
        self.assertEqual((buy['action'], buy['clue_slot'], buy['amount']), ('BUY_CLUE', 2, 3000))
        self.assertEqual(self.cycle.command(ready, snapshot, buy, 10).name, '购买线索')
        for no_purchase in (ready | {'balance': 2999}, ready | {'remaining_purchases': 0}):
            latest = state.update(no_purchase, LIMITS)
            skip = local_advice(latest)
            self.assertEqual(skip['action'], 'CONTINUE')
            self.assertEqual(self.cycle.command(no_purchase, latest, skip, 11).name, '继续')

    def test_adjust_then_confirm_exact_live_quote(self) -> None:
        self.snap['final_auction'] = {'legal_bids': [500000, 750000]}
        info = {'pending_bid': 250000, 'step': 250000, 'large_step': 1000000, 'highest_bid': 250000,
                'remaining_bids': 5, 'confirm_button': True, 'minimum_bid': 500000, 'is_leading': False,
                'small_raise_button': True}
        offer = WAIT | {'action': 'BID_FINAL', 'amount': 500000}
        self.assertEqual(self.step('FINAL_AUCTION', offer, seconds_left=12, balance=1000000, final_auction=info).name, '调高出价')
        at_quote = info | {'pending_bid': 500000}
        command = self.step('FINAL_AUCTION', offer, seconds_left=12, balance=1000000, final_auction=at_quote)
        self.assertEqual(command.name, '确认出价')
        self.assertTrue(command.final_bid.matches(at_quote | {'balance': 500000, 'seconds_left': 5}))
        self.assertFalse(command.final_bid.matches(at_quote | {'balance': 499999, 'seconds_left': 5}))
        self.cycle.sent(command, 2)
        self.assertIsNone(self.step('FINAL_AUCTION', offer, now=5, balance=1000000, seconds_left=9, final_auction=at_quote))

    def test_lowest_bid_uses_live_room_step_and_rechecks_conditions(self) -> None:
        self.snap['final_auction'] = {'legal_bids': [2000000]}
        quote = {'highest_bid': 1750000, 'minimum_bid': 2000000, 'step': 250000, 'remaining_bids': 4,
                 'is_leading': False, 'pending_bid': 1500000, 'minimum_button': True, 'confirm_button': False}
        offer = WAIT | {'action': 'BID_FINAL', 'amount': 2000000}
        command = self.step('FINAL_AUCTION', offer, seconds_left=4, balance=2166636, final_auction=quote, record_button=True)
        self.assertEqual(command.name, '最低出价')
        self.assertEqual(command.point, (1318, 1030))
        fresh = quote | {'balance': 2166636, 'seconds_left': 4, 'submit_label': '请提高出价'}
        self.assertTrue(command.final_bid.matches(fresh))
        for change in ({'balance': 1999999}, {'highest_bid': 2000000}, {'remaining_bids': 3},
                       {'minimum_button': False}, {'step': 500000}, {'seconds_left': 0}, {'submit_label': '已领先'}):
            with self.subTest(change=change):
                self.assertFalse(command.final_bid.matches(fresh | change))
        self.assertIsNone(self.step('FINAL_AUCTION', offer, seconds_left=4, balance=1999999, final_auction=quote))

    def test_manual_bid_uses_large_then_small_raises(self) -> None:
        self.snap['final_auction'] = {'legal_bids': [2000000, 2250000, 2500000, 2750000]}
        quote = {'highest_bid': 1750000, 'minimum_bid': 2000000, 'step': 250000, 'large_step': 1000000,
                 'remaining_bids': 4, 'small_raise_button': True, 'large_raise_button': True, 'minimum_button': True,
                 'is_leading': False, 'confirm_button': False}
        offer = WAIT | {'action': 'BID_FINAL', 'amount': 2750000}
        for pending, name in ((1500000, '调高大档出价'), (2500000, '调高出价'), (2750000, '确认出价')):
            info = quote | {'pending_bid': pending, 'confirm_button': pending == 2750000}
            command = self.step('FINAL_AUCTION', offer, seconds_left=12, balance=2900000, final_auction=info, record_button=True)
            self.assertEqual(command.name, name)
            if command.final_bid:
                self.assertFalse(command.final_bid.matches(info | {'pending_bid': 2500000, 'balance': 2900000, 'seconds_left': 10}))

    def test_read_both_clue_tabs_when_table_opens_first(self) -> None:
        opening = self.step('PUBLIC_CLUE', record_button=True, seconds_left=12)
        self.assertEqual(opening.name, '打开已有线索')
        self.cycle.sent(opening, 2)
        self.assertEqual(self.step('PUBLIC_CLUE', panel='TABLE').name, '读取线索记录')
        self.assertEqual(self.step('PUBLIC_CLUE', panel='RECORD').name, '关闭已有线索')
        self.assertIsNone(self.step('PUBLIC_CLUE', record_button=True, seconds_left=8))

    def test_stuck_early_confirmation_is_cancelled_without_duplicate_payment(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS)
        offer = WAIT | {'action': 'EARLY_AUCTION', 'amount': 50000}
        active = {'early_auction': {'available': True, 'fee': 50000}, 'seconds_left': 15, 'ui_spent': 19800,
                  'balance': 1560608, 'continue_button': True}
        dialog = {'payment': 50000, 'confirm': (1130, 685), 'cancel': (830, 685)}
        self.cycle.sent(self.step('PUBLIC_CLUE', offer, now=10, **active), 10)
        background = WAIT | {'action': 'CONTINUE'}
        self.assertIsNone(self.step('PUBLIC_CLUE', background, now=10.5, **active))
        first = self.step('EARLY_CONFIRM', now=11, **dialog)
        self.assertEqual(first.early_dialog, ('confirm', 50000))
        self.cycle.sent(first, 11)
        self.assertIsNone(self.step('EARLY_CONFIRM', now=12, **dialog))
        cancel = self.step('EARLY_CONFIRM', now=14, **dialog)
        self.assertEqual(cancel.early_dialog, ('cancel', None))
        self.assertEqual(self.cycle.early_disabled_match, self.snap['match_id'])
        self.assertIsNone(self.step('PUBLIC_CLUE', offer, now=15, **active))
        self.assertEqual(self.step('PUBLIC_CLUE', background, now=15, **active).name, '继续')

    def test_early_retry_requires_same_balance_and_spend(self) -> None:
        offer = WAIT | {'action': 'EARLY_AUCTION', 'amount': 50000}
        active = {'early_auction': {'available': True, 'fee': 50000}, 'seconds_left': 15,
                  'ui_spent': 19800, 'balance': 1560608}
        dialog = {'payment': 50000, 'confirm': (1130, 685), 'cancel': (830, 685)}
        for after in ({}, {'balance': 1510608}, {'ui_spent': 69800}):
            with self.subTest(after=after):
                self.cycle = AuctionCycle(DEFAULTS)
                self.cycle.sent(self.step('CLUE_AUCTION', offer, now=10, **active), 10)
                first = self.step('EARLY_CONFIRM', now=11, **dialog)
                self.cycle.sent(first, 11)
                retry = self.step('CLUE_AUCTION', offer, now=14, **(active | after))
                if after:
                    self.assertIsNone(retry)
                    self.assertIsNotNone(self.cycle.recovery_note)
                    continue
                self.assertEqual(retry.name, '重试提前竞拍')
                self.cycle.sent(retry, 14)
                second = self.step('EARLY_CONFIRM', now=15, **dialog)
                self.assertNotEqual(first.token, second.token)
                self.cycle.sent(second, 15)
                self.assertIsNone(self.step('CLUE_AUCTION', offer, now=18, **active))
                self.assertIsNotNone(self.cycle.recovery_note)

    def test_unexpected_early_dialog_only_cancels(self) -> None:
        command = self.step('EARLY_CONFIRM', now=1, payment=50000, confirm=(1130, 685), cancel=(830, 685))
        self.assertEqual(command.early_dialog, ('cancel', None))
        self.assertFalse(command.spend_once)

    def test_observed_early_transition_prevents_reopening_on_a_stale_frame(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS)
        offer = WAIT | {'action': 'EARLY_AUCTION', 'amount': 50000}
        active = {'early_auction': {'available': True, 'fee': 50000}, 'seconds_left': 15,
                  'ui_spent': 19800, 'balance': 1560608}
        self.cycle.sent(self.step('PUBLIC_CLUE', offer, now=10, **active), 10)
        self.step('EARLY_TRANSITION', now=11)
        self.assertIsNone(self.step('PUBLIC_CLUE', offer, now=14, **active))

    def test_missing_early_banner_uses_reference_lower_bound(self) -> None:
        memory = MatchMemory()
        memory.update({'phase': 'CLUE_AUCTION', 'round': 2}, LIMITS)
        final = {'phase': 'FINAL_AUCTION', 'ui_reference': {'low': 1000000, 'high': 3000000}, 'final_auction': {}}
        snapshot = memory.update(final, LIMITS, valuation_ratio=100, valuation_source='screen')
        self.assertTrue(snapshot['early_final'])
        self.assertEqual(snapshot['bid_valuation']['low'], 1000000)

    def test_loot_diamonds_and_stop_after_return(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS | {'matches': 1, 'venue': 'follow', 'keep_diamond_loot': True})
        self.assertIsNone(self.step('SETTLEMENT', next=True, settlement=settlement(500)))
        self.assertEqual(self.step('SETTLEMENT', now=3, next=True, settlement=settlement(500)).name, '结算下一步')
        slot = {'diamond': True, 'selected': False, 'row': 1, 'col': 2, 'point': (703, 530)}
        self.assertEqual(self.step('LOOT_SELECTION', loot=[slot], next=True).name, '选中钻石角标藏品')
        self.assertEqual(self.step('LOOT_SELECTION', loot=[slot | {'selected': True}], next=True).name, '带出下一步')
        self.assertEqual(self.cycle.count, 1)
        self.assertIsNone(self.step('LOBBY'))
        self.assertTrue(self.cycle.completed)
        self.cycle = AuctionCycle(DEFAULTS | {'matches': 0, 'venue': 'follow'})
        self.step('SETTLEMENT', next=True, settlement=settlement(500))
        self.step('SETTLEMENT', now=3, next=True, settlement=settlement(500))
        self.assertEqual(self.step('LOBBY', venue='大众场', entry_fee=0, lobby_balance=50000,
                                   character={'name': '叶瞬光'}).name, '匹配')

    def test_loot_options_keep_either_category_or_both(self) -> None:
        diamond = {'diamond': True, 'selected': False, 'row': 1, 'col': 1, 'point': (570, 530)}
        keycard = {'keycard': True, 'selected': False, 'row': 1, 'col': 2, 'point': (700, 530)}
        cases = ((False, False, '带出下一步'), (True, False, '选中钻石角标藏品'),
                 (False, True, '选中房卡'), (True, True, '选中钻石角标藏品'))
        for keep_diamond, keep_keycard, expected in cases:
            with self.subTest(diamond=keep_diamond, keycard=keep_keycard):
                self.cycle = AuctionCycle(DEFAULTS | {
                    'keep_diamond_loot': keep_diamond, 'keep_keycard_loot': keep_keycard,
                })
                self.assertEqual(self.step('LOOT_SELECTION', loot=[diamond, keycard], next=True).name, expected)
                self.assertEqual(self.step('LOOT_SELECTION', loot=[diamond | {'selected': True}, keycard], next=True).name,
                                 '选中房卡' if keep_keycard else '带出下一步')
                self.assertEqual(self.step('LOOT_SELECTION', loot=[keycard | {'selected': True}], next=True).name,
                                 '带出下一步')

    def test_match_timing_and_signed_net_recorded_once(self) -> None:
        self.cycle = AuctionCycle(DEFAULTS | {'matches': 3})
        self.step('MATCH_READY', now=10)
        self.step('ROUND_TRANSITION', now=14)
        self.step('CLUE_PURCHASE', now=20)
        self.assertIsNone(self.step('SETTLEMENT', next=True, now=74))
        self.assertEqual(self.cycle.count, 0)
        self.step('SETTLEMENT', next=True, now=76, settlement=settlement(1300) | {'box_value': 100})
        self.assertIsNone(self.step('SETTLEMENT', next=True, now=77, settlement=settlement(1300)))
        self.step('SETTLEMENT', next=True, now=78, settlement=settlement(1300))
        self.assertEqual(self.cycle.last_result.duration_seconds, 60)
        self.step('LOOT_SELECTION', next=True, now=78)
        self.assertEqual(self.cycle.count, 1)

        self.snap['match_id'] = 'second'
        self.step('CLUE_PURCHASE', now=86)
        self.step('SETTLEMENT', next=True, now=146, settlement=settlement(-500))
        self.step('SETTLEMENT', next=True, now=147, settlement=settlement(-500))
        self.assertEqual(self.cycle.last_result.duration_seconds, 60)
        self.assertEqual(self.cycle.total_net, 800)

        self.snap['match_id'] = 'third'
        self.step('SETTLEMENT', next=True, now=200)
        self.step('SETTLEMENT', next=True, now=205)
        self.assertEqual((self.cycle.count, self.cycle.known_net_count, self.cycle.total_net), (3, 2, 800))
        self.assertIsNone(self.cycle.last_result.personal_net)
        self.assertIsNone(self.cycle.last_result.duration_seconds)


if __name__ == '__main__':
    unittest.main()
