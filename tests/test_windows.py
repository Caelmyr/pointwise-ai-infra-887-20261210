from turntable.dial import Dial
from turntable.replay import booth, key_hit, stripe_rows
from turntable.scans import Hit, reduce_windows
from fixture import Sample


def windows_for(offset, cuts=((0, 5), (5, 8))):
    stripes = stripe_rows(offset)
    blocks = []
    for index, (first, last) in enumerate(cuts):
        rows = stripes[first:last]
        if index == len(cuts) - 1:
            rows = rows + [key_hit(offset, 'anchor')]
        blocks.append(dict(window=f'w{index}', rows=rows))
    return blocks


class TestWindows(Sample):
    def test_overlapping_unequal_windows_reduce_to_reviewable_evidence(self):
        windows = windows_for(1)
        # Re-send the anchor and a stripe row inside an adjacent window.
        windows.append(dict(window='w2', rows=[key_hit(1, 'anchor'), stripe_rows(1)[6]]))
        hits, evidence = reduce_windows(Dial.parse(booth()), windows)
        self.assertEqual(len(hits), 9)
        self.assertEqual(evidence['raw_rows'], 11)
        self.assertEqual(evidence['repeated_observations'], ['key-anchor', 'stripe-6'])
        self.assertEqual(evidence['coverage']['key']['ticks'], [3])
        self.assertEqual(evidence['coverage']['stripe']['seen'], 8)

    def test_conflicting_same_identity_observation_is_rejected(self):
        good = key_hit(1, 'anchor')
        bad = good | {'signal': 4}
        windows = [dict(window='w1', rows=stripe_rows(1) + [good]),
                   dict(window='w2', rows=[bad])]
        with self.assertRaisesRegex(ValueError, 'conflicting observation key-anchor'):
            reduce_windows(Dial.parse(booth()), windows)

    def test_zero_weight_keeps_identity_but_cannot_support_phase(self):
        anchor = Hit.parse(Dial.parse(booth()), key_hit(1, 'anchor') | {'weight': 0})
        windows = [dict(window='w1', rows=stripe_rows(1)),
                   dict(window='w2', rows=[anchor.json()])]
        hits, evidence = reduce_windows(Dial.parse(booth()), windows)
        self.assertEqual(len(hits), 9)
        self.assertEqual(evidence['coverage']['key']['weight'], 0)
        self.assertEqual(evidence['coverage']['key']['ticks'], [])
        self.assertEqual(evidence['windows'][1]['zero_weight'], 1)

    def test_reshard_and_shuffle_keep_loss_support_ties_and_coverage(self):
        first = windows_for(1)
        second = [dict(window='p9', rows=list(reversed(stripe_rows(1)[4:]))),
                  dict(window='p1', rows=stripe_rows(1)[:4] + [key_hit(1, 'anchor')]),
                  dict(window='p3', rows=[key_hit(1, 'anchor')])]
        dial = Dial.parse(booth())
        hits_a, evidence_a = reduce_windows(dial, first)
        hits_b, evidence_b = reduce_windows(dial, second)
        self.assertEqual(hits_a, hits_b)
        self.assertEqual(evidence_a['coverage'], evidence_b['coverage'])
        self.call('/scan/deposit-windows', dict(name='scan-a', dial='spinner', windows=first))
        self.call('/scan/deposit-windows', dict(name='scan-b', dial='spinner', windows=second))
        fitted_a = self.call('/phase/loss', dict(name='scan-a'))
        fitted_b = self.call('/phase/loss', dict(name='scan-b'))
        self.assertEqual(fitted_a['losses'], fitted_b['losses'])
        self.assertEqual(fitted_a['best'], fitted_b['best'])
        self.assertEqual(fitted_a['support'], fitted_b['support'])
        self.assertEqual(fitted_a['best'], [1])
        self.assertEqual(fitted_a['margin'], 25)

    def test_periodic_stripes_without_anchor_keep_a_four_way_tie(self):
        windows = [dict(window='only', rows=stripe_rows(1))]
        self.call('/scan/deposit-windows', dict(name='lonely', dial='spinner', windows=windows))
        view = self.call('/phase/loss', dict(name='lonely'))
        self.assertEqual(view['best'], [1, 3, 5, 7])
        self.assertIsNone(view['chosen'])
        with self.assertRaisesRegex(ValueError, 'not unique'):
            self.call('/phase/review', dict(name='bad', scan='lonely', offset=1, operator='op'))

    def test_two_round_chain_moves_anchor_from_tick_three_to_five(self):
        a = windows_for(1)
        b = windows_for(3)
        self.call('/scan/deposit-windows', dict(name='round-a', dial='spinner', windows=a))
        self.call('/scan/deposit-windows', dict(name='round-b', dial='spinner', windows=b))
        self.call('/phase/review', dict(name='pa', scan='round-a', offset=1, operator='op'))
        self.call('/phase/review', dict(name='pb', scan='round-b', offset=3, operator='op'))
        compare = self.call('/phase/compare', dict(first='round-a', second='round-b'))
        self.assertEqual(compare['first'], [1])
        self.assertEqual(compare['second'], [3])
        self.assertFalse(compare['same_minimizers'])
        reduction = self.call('/scan/reduce', dict(dial='spinner', windows=a))
        self.assertEqual(reduction['unique_observations'], 9)
