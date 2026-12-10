from turntable.rig import Rig, editor_tick, editor_progress
from turntable.dial import Dial
from turntable.replay import booth
from fixture import Sample


class TestRig(Sample):
    def test_restrictions_turn_across_zero_and_have_clear_ranges(self):
        rig = self.rig(restrictions=[[7,1],[2,2]])
        view = rig['zone_view']
        self.assertEqual(view['coverage'],4)
        self.assertEqual(view['clear'],4)
        self.assertEqual([row['kind'] for row in view['runs']],['protected','clear','protected'])
        self.assertEqual(view['runs'][0]['ticks'],[0,1,2])
        self.assertEqual(view['runs'][2]['ticks'],[7])
        self.assertEqual(self.call('/rig/read',dict(name='floor')),rig)

    def test_profile_rejects_non_boolean_permission_and_mutation(self):
        expected = self.rig()
        for change in [dict(blackout=0),dict(reverse=1),dict(stabilize=-1),dict(restrictions=[[9,0]])]:
            with self.subTest(change=change),self.assertRaises(ValueError):
                self.rig(**change)
        with self.assertRaisesRegex(ValueError,'differs'):
            self.rig(stabilize=5)
        result = self.rig()
        self.assertEqual(result,expected)
        self.assertEqual(result['stabilize'],2)

    def test_storyboard_offset_only_applies_to_same_reference(self):
        data = self.rig()
        rig = Rig.parse(data,Dial.parse(booth()))
        self.assertEqual(editor_tick(dict(dial='spinner',offset=1),7,rig),0)
        self.assertEqual(editor_tick(dict(dial='spinner',offset=1),0,rig),1)
        with self.assertRaisesRegex(ValueError,'different dial'):
            editor_tick(dict(dial='other',offset=1),0,rig)
        with self.assertRaisesRegex(ValueError,'storyboard'):
            editor_tick(dict(dial='spinner',offset=1),-1,rig)

    def test_reel_start_position_and_origin_cannot_be_silently_changed(self):
        self.rig()
        first = self.reel()
        self.assertEqual(self.reel(),first)
        with self.assertRaisesRegex(ValueError,'other conditions'):
            self.reel(frame=1)
        with self.assertRaisesRegex(ValueError,'invalid'):
            self.reel('name',direction=True)
        pose = self.call('/reel/read',dict(name='take'))['pose']
        self.assertEqual(pose,dict(tick=1,frame=19,direction=1,light=True))
        self.assertEqual(self.call('/reel/list',dict(rig='floor',light=False)),[])
        self.assertEqual(self.call('/reel/list',dict(rig='floor',light=True))[0]['pose'],pose)

    def test_progress_keeps_raw_checkpoint_and_large_missing_range(self):
        self.setup_tape()
        self.compile()
        tape = self.call('/tape/download',dict(name='one'))
        self.call('/tape/execute',dict(name='one',digest=tape['digest']))
        status = self.call('/reel/progress',dict(name='take',frame=1000))
        self.assertEqual(status['missing'],[[21,1001]])
        self.assertEqual(status['take_count'],1)
        self.assertFalse(status['through'])
        check = self.call('/reel/checkpoints',dict(name='take',stops=[19,20,22]))
        self.assertEqual([row['origin'] for row in check['checkpoints']],['preloaded','tape','unknown'])
        self.assertEqual(check['checkpoints'][1]['tick'],3)
        self.assertTrue(self.call('/reel/inspection',dict(name='take'))['valid'])

    def test_compact_ledger_identifies_repeated_camera_position(self):
        self.setup_tape()
        for index in (20,21):
            key = f'shot-{index}'
            compiled = self.compile(key,frame=index)
            self.call('/tape/execute',dict(name=key,digest=compiled['tape']['digest']))
        report = self.call('/reel/sheet',dict(name='take'))
        self.assertEqual(report['reused_positions'],[3])
        self.assertEqual(report['positions'],[dict(tick=3,first=20,last=21,takes=2)])
        timeline = self.call('/reel/ledger',dict(name='take',after=20))
        self.assertEqual([row['frame'] for row in timeline['frames']],[21])
        raw = self.call('/reel/read',dict(name='take'))
        self.assertTrue(editor_progress(raw,21)['through'])
