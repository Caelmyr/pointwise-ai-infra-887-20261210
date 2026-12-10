from turntable.dial import Dial
from turntable.phase import fit_phase, moments, score_rows
from turntable.replay import booth, truth
from turntable.scans import Hit
from fixture import Sample


class TestPhase(Sample):
    def test_exact_integer_loss_at_every_phase_matches_row_oracle(self):
        dial = Dial.parse(booth())
        noisy = [Hit.parse(dial,row | {'signal':row['signal']+int(row['tick']==2),'weight':5000}) for row in truth(1)]
        fitted = fit_phase(dial,noisy)
        self.assertEqual(fitted['losses'],score_rows(dial,noisy))
        self.assertEqual(fitted['floor'],10000)
        self.assertEqual(fitted['chosen'],1)
        self.assertEqual(fitted['weight'],dict(stripe=40000,key=40000))
        self.assertEqual(len(moments(noisy)),16)
        self.assertEqual(fit_phase(dial,reversed(noisy)),fitted)

    def test_equal_periodic_summary_does_not_select_absolute_orientation(self):
        a = self.scan(1,'a','stripe')
        b = self.scan(3,'b','stripe')
        self.assertEqual(a['bands'],b['bands'])
        view = self.call('/phase/loss',dict(name='a'))
        self.assertEqual(view['best'],[1,3,5,7])
        self.assertIsNone(view['chosen'])
        self.assertEqual(view['margin'],8)
        both = self.scan(3,'all')
        self.assertEqual(both['bands']['stripe'],a['bands']['stripe'])
        self.assertEqual(self.call('/phase/loss',dict(name='all'))['best'],[3])

    def test_per_band_evidence_quantifies_loss_contribution(self):
        self.scan()
        contribution = self.call('/phase/contribution',dict(name='aligned',band='key'))
        self.assertEqual(contribution['before'],[1,3,5,7])
        self.assertEqual(contribution['after'],[1])
        self.assertEqual(contribution['removed'],[3,5,7])
        differences = self.call('/phase/explain',dict(name='aligned',first=1,second=3))
        self.assertEqual(differences['delta'],50)
        self.assertEqual({row['band'] for row in differences['places']},{'key'})
        self.assertEqual(self.call('/phase/holdout',dict(name='aligned'))['key']['best'],[1,3,5,7])

    def test_zero_weight_neither_observes_a_cell_nor_breaks_ties(self):
        dial = Dial.parse(booth())
        rows = [Hit.parse(dial,row | {'weight':int(row['band']=='stripe')}) for row in truth(1)]
        likelihood = fit_phase(dial,rows)
        self.assertEqual(likelihood['weight'],dict(stripe=8,key=0))
        self.assertEqual(likelihood['support'],dict(stripe=8,key=0))
        self.assertEqual(likelihood['best'],[1,3,5,7])
        zero_rows = [Hit(row.observation,row.band,row.tick,row.signal,0) for row in rows]
        with self.assertRaisesRegex(ValueError,'positive weight'):
            fit_phase(dial,zero_rows)

    def test_review_pins_immutable_evidence_and_only_accepts_actual_minimum(self):
        basic = self.scan()
        first = self.phase()
        self.assertEqual(first['source_digest'],basic['digest'])
        self.assertEqual(self.phase(),first)
        with self.assertRaisesRegex(ValueError,'not a minimum'):
            self.phase(offset=3)
        with self.assertRaisesRegex(ValueError,'different evidence'):
            self.call('/phase/review',dict(name='cal',scan='aligned',offset=1,operator='replacement'))
        [proof] = self.call('/phase/review-log',dict(dial='spinner'))
        self.assertTrue(proof['intact'])
        self.assertTrue(proof['unique'])

    def test_adjacent_minimum_lists_and_residuals_can_be_cross_checked(self):
        self.scan(1)
        self.scan(3,'moved')
        change = self.call('/phase/compare',dict(first='aligned',second='moved'))
        self.assertEqual((change['first'],change['second']),([1],[3]))
        self.assertFalse(change['same_minimizers'])
        ordered = self.call('/phase/alternatives',dict(name='moved',limit=3))
        self.assertEqual(ordered[0]['offset'],3)
        self.assertEqual(ordered[0]['score'],0)
        residual = self.call('/phase/residual',dict(name='moved',offset=1,limit=1))
        self.assertEqual(residual['cumulative_loss'],50)
        self.assertEqual(residual['samples'],2)
        self.assertEqual(residual['largest'][0]['loss'],25)

    def test_uneven_independent_chunks_add_the_full_score_vector(self):
        dial = Dial.parse(booth())
        source = truth(7)
        hits = [Hit.parse(dial,row) for row in source]
        partials = [fit_phase(dial,hits[:7]),fit_phase(dial,hits[7:15]),fit_phase(dial,hits[15:])]
        baseline = fit_phase(dial,hits)
        sums = [sum(table['losses'][phase] for table in partials) for phase in range(dial.steps)]
        self.assertEqual(sums,baseline['losses'])
        self.assertEqual(baseline['best'],[7])
        self.assertEqual(len(partials[2]['losses']),8)
        self.assertEqual(sum(partials[2]['weight'].values()),1)
        self.assertNotEqual([table['best'] for table in partials],[[7]]*3)

    def test_large_detector_scale_cancels_exactly_at_intensity_limit(self):
        dial = Dial.parse(dict(key='limit',steps=4,bands=dict(key=[4096,4096,4095,4096])))
        hits = [Hit(f'h-{i}','key',i%4,dial.intensity('key',i,2),5000) for i in range(2001)]
        fitted = fit_phase(dial,hits)
        self.assertEqual(fitted['chosen'],2)
        self.assertEqual(fitted['floor'],0)
        self.assertEqual(fitted['support'],dict(key=4))
        self.assertEqual(fitted['weight'],dict(key=10005000))
        self.assertEqual(fitted['losses'],score_rows(dial,hits))
        self.assertEqual(moments(hits)['key',0].weight,2505000)
