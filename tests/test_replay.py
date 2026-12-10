from random import getstate

from turntable.replay import benchmark, budget_trial, data_set, demo, direct_profile, fuzz, noise_profile, rotate_check, loss_slopes
from fixture import Sample


class TestReplay(Sample):
    def test_replay_is_deterministic_and_circularly_equivariant(self):
        prior = getstate()
        first = fuzz(71,12,99)
        second = fuzz(71,12,99)
        self.assertEqual(first,second)
        self.assertEqual(prior,getstate())
        self.assertNotEqual(first['cases'],fuzz(71,12,100)['cases'])
        self.assertEqual(first['passed'],12)
        self.assertTrue(all(row['cyclic'] and row['exact'] for row in first['cases']))
        self.assertGreaterEqual(len({row["offset"] for row in first["cases"]}), 5)

    def test_benchmark_runs_real_oracle_and_traces_allocations(self):
        run = benchmark(31,3,7)
        self.assertEqual(run['rows'],32)
        self.assertEqual(run['repeat'],3)
        self.assertGreater(run['peak_bytes'],0)
        self.assertGreater(run['scans_per_second'],0)
        self.assertGreaterEqual(run['p95_ms'],run['p50_ms'])
        self.assertEqual(run['weights'].keys(),{'key','stripe'})
        with self.assertRaises(ValueError):
            benchmark(31,1,7)

    def test_optional_marker_can_disambiguate_equal_periodic_descriptions(self):
        comparison = rotate_check(1,3)
        self.assertTrue(comparison['same_periodic_candidates'])
        a,b = comparison['contrasts']
        self.assertEqual(a['stripe_candidates'],[1,3,5,7])
        self.assertEqual(b['stripe_candidates'],a['stripe_candidates'])
        self.assertEqual((a['sole_key_signal'],a['sole_key_weight']),(b['sole_key_signal'],b['sole_key_weight']))
        self.assertEqual((a['combined'],b['combined']),([1],[3]))
        self.assertEqual((a['key_tick'],b['key_tick']),(3,5))

    def test_batch_probe_counts_last_partial_window_and_loss(self):
        batch = budget_trial(29,7,9)
        self.assertEqual([row['rows'] for row in batch['batches']],[7,7,7,7,2])
        self.assertEqual(batch['batches'][-1]['offset'],28)
        self.assertTrue(batch['equal'])
        reference = direct_profile(29,9)
        self.assertTrue(reference['agreement'])
        self.assertEqual(batch['loss'],reference['estimator'])
        self.assertLessEqual(reference['active_cells'],16)

    def test_generator_and_noise_diagnostic_preserve_direct_agreement(self):
        controls = noise_profile(26,77,0)
        self.assertEqual(controls['shift'],[])
        changed = noise_profile(26,77,3)
        self.assertTrue(changed['same_direct'])
        self.assertGreater(len(changed['shift']),0)
        dial,rows = data_set(26,77)
        self.assertEqual(len({row.observation for row in rows}),27)
        self.assertEqual(dial.steps,8)
        self.assertEqual(rows[-1].weight,100)
        gradient = loss_slopes(26,77)
        self.assertTrue(gradient['closed'])
        self.assertEqual(gradient['slopes'][-1]['last'],0)

    def test_demo_runs_real_tape_consumer_and_records_exposure(self):
        showcase = demo(self.call)
        self.assertEqual(showcase['phase'],1)
        self.assertEqual(showcase['execution']['final']['frame'],20)
        self.assertEqual(showcase['ledger']['pose']['tick'],3)
        self.assertEqual(showcase['execution']['incidents'],[])
        self.assertIs(self.call('/reel/read',dict(name='feature'))['pose']['light'],True)
        self.assertTrue(self.call('/tape/reconcile',dict(name='first-plate'))['complete'])
