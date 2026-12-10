from pathlib import Path
from tempfile import TemporaryDirectory

from turntable.board import Notebook
from turntable.replay import booth, continuation
from fixture import Sample


class TestContinuation(Sample):
    def test_blackout_tape_protects_zone_and_exposes_frame_21_once(self):
        result = continuation(self.call)
        tape = result['tape']
        # The actually downloaded CSV, not just a plan, carries the promises.
        self.assertEqual(tape['csv'],
                         'command,tick,value\n'
                         'move,7,1\nlight,7,0\nmove,0,1\nmove,1,1\nlight,1,1\nexpose,1,21\n')
        self.assertEqual(tape['warnings'], ['monitoring-blackout-through-protected-zone'])
        execution = result['execution']
        self.assertEqual(execution['incidents'], [])
        self.assertTrue(execution['final']['light'])
        self.assertEqual(execution['final']['tick'], 1)
        self.assertEqual(execution['exposures'], [dict(row=6, frame=21, tick=1, elapsed=3, light=True)])
        # Control beats counted from real simulated actions: three move pulses.
        self.assertEqual(execution['elapsed'], 3)
        # Retry returns the stored execution and never books a second exposure.
        self.assertEqual(result['retry'], execution)
        self.assertEqual(len(result['ledger']['frames']), 1)
        self.assertTrue(result['reconciliation']['complete'])

    def test_reverse_disposition_keeps_light_on_and_pays_backlash_holds(self):
        result = continuation(self.call)
        reverse = result['reverse']
        self.assertEqual(reverse['tape']['csv'],
                         'command,tick,value\n'
                         'move,5,-1\nmove,4,-1\nmove,3,-1\nmove,2,-1\nmove,1,-1\n'
                         'hold,1,1\nhold,1,1\nexpose,1,21\n')
        run = reverse['execution']
        self.assertEqual(run['incidents'], [])
        self.assertEqual(run['light_events'], [])
        self.assertEqual(run['final']['direction'], -1)
        self.assertTrue(run['final']['light'])
        self.assertEqual(run['elapsed'], 7)
        self.assertEqual(run['exposures'][0]['tick'], 1)

    def test_restart_from_journal_replays_same_tape_without_double_exposure(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp) / 'take.json')
            first = Notebook(path)
            bundle = continuation(first)
            digest = bundle['tape']['digest']
            reopened = Notebook(path)
            again = reopened('/tape/execute', dict(name='plate-21', digest=digest))
            self.assertEqual(again, bundle['execution'])
            reel = reopened('/reel/read', dict(name='feature'))
            self.assertEqual(len(reel['history']), 1)
            self.assertEqual(reel['history'][0]['frame'], 21)
            self.assertEqual(reel['pose']['tick'], 1)
            self.assertTrue(reel['pose']['light'])

    def test_walkthrough_normal_sample_still_exposes_frame_20_at_tick_three(self):
        result = continuation(self.call)
        self.assertEqual(result['stripe_ambiguity'], [1, 3, 5, 7])
        self.assertEqual(result['round_a']['phase'], 1)
        self.assertEqual(result['round_b']['phase'], 3)
        # Re-splitting windows must not move the effective observation coverage.
        a = result['round_a']
        self.assertEqual(a['reduction']['coverage'], a['reshard']['coverage'])
        b = result['round_b']
        self.assertEqual(b['reduction']['coverage'], b['reshard']['coverage'])

    def test_rig_without_blackout_or_reverse_refuses_to_compile(self):
        self.scan()
        self.phase()
        self.call('/rig/register', dict(name='locked', dial='spinner', restrictions=[[0, 0]],
                                        stabilize=2, blackout=False, reverse=False))
        self.call('/reel/start', dict(name='shot', rig='locked', tick=6, frame=20,
                                      direction=1, light=True))
        with self.assertRaisesRegex(ValueError, 'no path can keep the monitoring light safe'):
            self.call('/tape/compile', dict(name='x', reel='shot', phase='cal', angle=0, frame=21))
