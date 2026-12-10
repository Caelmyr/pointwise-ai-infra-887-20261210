from turntable.dial import Dial
from turntable.replay import booth, truth
from turntable.scans import Hit, csv_decode, csv_encode, screen, summary
from fixture import Sample


class TestScans(Sample):
    def test_observation_retains_periodic_coordinates_and_zero_weights(self):
        standard = Dial.parse(booth())
        row = truth(1)[0]
        self.assertEqual(Hit.parse(standard,row | {'weight':0}).weight,0)
        for bad in [dict(tick=True),dict(tick=8),dict(band='absent'),dict(signal=5000),dict(weight=-1)]:
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                Hit.parse(standard,row | bad)
        digest = self.scan()
        self.assertEqual(digest['samples'],16)
        self.assertEqual(digest['bands']['stripe']['ticks'],list(range(8)))

    def test_normalization_ignores_exact_repeats_but_preserves_raw_content(self):
        dial = Dial.parse(booth())
        raw = truth(3)
        normalized = screen(dial,raw+raw[::-1])
        self.assertEqual(len(normalized),16)
        self.assertEqual(normalized,screen(dial,raw[::-1]))
        self.assertEqual(sum(len(row['ticks']) for row in summary(normalized).values()),16)
        changed = raw[0] | {'signal':3}
        with self.assertRaisesRegex(ValueError,raw[0]['observation']):
            screen(dial,[raw[0],changed])
        uri = dict(name='bound',dial='spinner',rows=raw)
        self.assertEqual(self.call('/scan/deposit',uri),self.call('/scan/deposit',uri | dict(rows=raw[::-1])))

    def test_duplicate_observation_check_distinguishes_conflicts(self):
        a = truth(1)
        b = [row | {'signal':row['signal']+1} if row['observation']=='stripe-0' else row for row in a[:-1]]
        self.call('/scan/deposit',dict(name='a',dial='spinner',rows=a))
        self.call('/scan/deposit',dict(name='b',dial='spinner',rows=b))
        overlap = self.call('/scan/overlap',dict(first='a',second='b'))
        self.assertEqual(overlap['only_left'],['key-7'])
        self.assertEqual(overlap['only_right'],[])
        self.assertEqual(len(overlap['repeated']),14)
        self.assertEqual(overlap['conflicts'][0]['id'],'stripe-0')
        stats = self.call('/scan/strength',dict(first='a',last='b'))
        self.assertEqual(stats[1]['total_change'],1)

    def test_csv_roundtrip_rejects_incorrect_width_and_values(self):
        dial = Dial.parse(booth())
        items = screen(dial,truth(7))
        text = csv_encode(items)
        self.assertEqual(csv_decode(text),[row.json() for row in items])
        self.assertEqual(self.call('/scan/from-csv',dict(name='csv-in',dial='spinner',text=text))['samples'],16)
        with self.assertRaisesRegex(ValueError,'header'):
            csv_decode('band,weight,tick\n')
        with self.assertRaisesRegex(ValueError,'line 2'):
            csv_decode('observation,band,tick,signal,weight\nz,key,six,3,1\n')
        with self.assertRaisesRegex(ValueError,'line 2'):
            csv_decode('observation,band,tick,signal,weight\nz,key,5,3\n')

    def test_sweep_marks_observed_and_missing_across_boundary(self):
        orbit = truth(1)
        rows = [item | {'weight':0} if item['tick']==0 else item for item in orbit if item['band']=='key']
        self.call('/scan/deposit',dict(name='edge',dial='spinner',rows=rows))
        report = self.call('/scan/sweep',dict(name='edge',first=6,last=1))
        self.assertEqual(report['ticks'],[6,7,0,1])
        self.assertEqual(report['bands'][0]['seen'],[6,7,1])
        self.assertEqual(report['bands'][0]['missing'],[0])
        self.assertEqual(report['bands'][1]['missing'],[6,7,0,1])
        self.assertEqual(self.call('/scan/gaps',dict(name='edge'))['key'],[dict(tick=0,count=0)])

    def test_immutable_scans_keep_dial_scope_and_digest(self):
        first = self.scan()
        with self.assertRaisesRegex(ValueError,'other data'):
            self.scan(3)
        second = self.scan(3,'other')
        self.assertNotEqual(first['digest'],second['digest'])
        self.assertEqual(self.call('/scan/read',dict(name='aligned')),first)
        with self.assertRaisesRegex(ValueError,'overwritten'):
            self.call('/dial/install',booth() | dict(bands={'key':[1]*8}))
        self.assertEqual([row['name'] for row in self.call('/scan/list',dict(dial='spinner'))],['aligned','other'])
