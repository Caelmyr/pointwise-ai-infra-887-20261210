from turntable.dial import Dial
from turntable.moves import alternatives, blackout_windows, deadline, execute, standard_tape
from turntable.replay import booth
from turntable.rig import Rig
from fixture import Sample


class TestMoves(Sample):
    def setUp(self):
        super().setUp()
        self.geometry = Rig.parse(dict(name='floor',dial='spinner',restrictions=[[0,0]],stabilize=2),Dial.parse(booth()))
        self.pose = dict(tick=6,frame=20,light=True,direction=1)

    def test_shortest_path_crosses_guard_and_reverse_counts_settling(self):
        clockwise,away = alternatives(self.geometry,6,1,1)
        self.assertEqual(clockwise['path'],[7,0,1])
        self.assertEqual(away['path'],[5,4,3,2,1])
        self.assertEqual(clockwise['protected'],[0])
        self.assertEqual(away['protected'],[])
        self.assertTrue(clockwise['blackout_required'])
        self.assertTrue(clockwise['feasible'])
        self.assertTrue(away['feasible'])
        self.assertEqual(away['stabilize'],2)
        self.assertTrue(away['changes_direction'])
        output = standard_tape(self.geometry,dict(dial='spinner',offset=1),self.pose,0,21)
        self.assertEqual(output['warnings'],['monitoring-blackout-through-protected-zone'])
        self.assertEqual(output['disposition'],'blackout')
        self.assertEqual(output['entries'][-1],dict(command='expose',tick=1,value=21))
        # The downloaded tape itself switches the light off before the guard.
        self.assertEqual(output['entries'],[
            dict(command='move',tick=7,value=1),
            dict(command='light',tick=7,value=0),
            dict(command='move',tick=0,value=1),
            dict(command='move',tick=1,value=1),
            dict(command='light',tick=1,value=1),
            dict(command='expose',tick=1,value=21),
        ])

    def test_blackout_compiler_tape_executes_without_incidents_and_restores_light(self):
        program = standard_tape(self.geometry,dict(dial='spinner',offset=1),self.pose,0,21)
        motion = execute(self.geometry,self.pose,program['entries'])
        self.assertEqual(motion['elapsed'],3)
        self.assertEqual(motion['final']['frame'],21)
        self.assertEqual(motion['final']['tick'],1)
        self.assertTrue(motion['final']['light'])
        self.assertEqual(motion['incidents'],[])
        self.assertEqual(motion['exposures'][0]['tick'],1)
        self.assertEqual(self.pose['tick'],6)
        self.assertEqual(blackout_windows(motion),[dict(start=1,stop=3,ticks=2,resumed=True)])

    def test_machine_probe_verifies_light_commands_and_measured_interruption(self):
        encode = lambda action,tick,value: dict(command=action,tick=tick,value=value)
        actions = [encode('move',7,1),encode('light',7,0),encode('move',0,1),encode('move',1,1),
                   encode('light',1,1),encode('expose',1,21)]
        outcome = execute(self.geometry,self.pose,actions)
        self.assertEqual(outcome['incidents'],[])
        self.assertEqual(outcome['elapsed'],3)
        self.assertEqual(blackout_windows(outcome),[dict(start=1,stop=3,ticks=2,resumed=True)])
        self.assertTrue(outcome['exposures'][0]['light'])
        with self.assertRaisesRegex(ValueError,'monitoring is off'):
            execute(self.geometry,self.pose,actions[:4]+actions[-1:])

    def test_reverse_requires_extra_holds_before_contiguous_expose(self):
        motion = [dict(command='move',tick=tick,value=-1) for tick in [5,4,3,2,1]]
        shutter = dict(command='expose',tick=1,value=21)
        with self.assertRaisesRegex(ValueError,'backlash'):
            execute(self.geometry,self.pose,motion+[shutter])
        ending = motion+[dict(command='hold',tick=1,value=2),shutter]
        result = execute(self.geometry,self.pose,ending)
        self.assertEqual(result['elapsed'],7)
        self.assertEqual(result['incidents'],[])
        self.assertEqual(result['final']['direction'],-1)
        overruns = deadline(self.geometry,self.pose,ending,6)
        self.assertFalse(overruns['fits'])
        self.assertEqual(overruns['first_overrun']['command'],'hold')

    def test_illegal_pulses_and_frame_replay_are_detected_by_consumer(self):
        cases = [(dict(command='move',tick=0,value=1),'nonadjacent'),
                 (dict(command='hold',tick=4,value=1),'another tick'),
                 (dict(command='expose',tick=6,value=20),'replay'),
                 (dict(command='move',tick=7,value=0),'direction')]
        for action, detail in cases:
            with self.subTest(action=action), self.assertRaisesRegex(ValueError,detail):
                execute(self.geometry,self.pose,[action])
        with self.assertRaisesRegex(ValueError,'immediately'):
            standard_tape(self.geometry,dict(offset=1,dial='spinner'),self.pose,0,23)
        self.assertEqual(execute(self.geometry,self.pose,[])['exposures'],[])

    def test_heatmap_keeps_two_paths_and_permissions_for_every_target(self):
        self.rig(reverse=False)
        output = self.call('/rig/sweep-matrix',dict(name='floor',start=6,prior=1))
        self.assertEqual(len(output['counts']),16)
        a,b = [row for row in output['counts'] if row['target']==1]
        self.assertEqual((a['steps'],a['protected']), (3,1))
        self.assertEqual((b['steps'],b['settling']), (5,2))
        self.assertTrue(a['permitted'])
        self.assertFalse(b['permitted'])

    def test_blackout_constraint_and_unrestored_monitor_are_visible(self):
        halted = [dict(command='light',tick=6,value=0),dict(command='move',tick=7,value=1)]
        execution = execute(self.geometry,self.pose,halted)
        self.assertFalse(execution['final']['light'])
        self.assertEqual(execution['light_events'][0]['tick'],6)
        self.assertEqual(blackout_windows(execution),[dict(start=0,stop=1,ticks=1,resumed=False)])
        basic = self.geometry.json()
        forbidden = Rig.parse(basic | {'blackout':False},Dial.parse(booth()))
        with self.assertRaisesRegex(ValueError,'cannot interrupt'):
            execute(forbidden,self.pose,halted)
        self.assertEqual(execute(forbidden,self.pose,halted[1:])['final']['tick'],7)
