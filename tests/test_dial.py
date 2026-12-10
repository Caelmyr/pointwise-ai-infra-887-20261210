from turntable.dial import Dial, arc, auto_matches, band_contrast, directions, discriminators, mark_inventory, reference, relative_arc, spans, sweep, zones, zones_view
from turntable.replay import booth
from fixture import Sample


class TestDial(Sample):
    def test_phase_reference_wraps_around_both_sides(self):
        dial = Dial.parse(booth())
        self.assertEqual(dial.intensity('key',1,7),5)
        self.assertEqual(dial.intensity('key',9,7),5)
        self.assertEqual(dial.intensity('key',-7,7),5)
        self.assertEqual(dial.intensity('key',0,7),0)
        view = reference(dial,7)
        self.assertEqual(view['ticks'][1]['bands']['key'],5)
        self.assertEqual(view['ticks'][-1]['tick'],7)
        self.assertEqual(view['offset'],7)
        with self.assertRaises(ValueError):
            reference(dial,8)

    def test_reference_payload_validates_full_turn_and_bounds(self):
        for mutation in [dict(steps=True),dict(steps=257),dict(bands={}),dict(bands=dict(short=[1])),
                         dict(bands=dict(big=[9000]*8)),dict(bands=dict(b=[False]*8))]:
            with self.subTest(mutation=mutation), self.assertRaises(ValueError):
                Dial.parse(booth() | mutation)
        dial = Dial.parse(booth())
        self.assertEqual(dial.json(),booth())
        with self.assertRaisesRegex(ValueError,'unknown'):
            dial.intensity('closed',0)

    def test_symmetric_band_and_unique_marker_are_separately_auditable(self):
        dial = Dial.parse(booth())
        self.assertEqual(dial.symmetry(['stripe']),[0,2,4,6])
        self.assertEqual(dial.symmetry(),[0])
        landmarks = discriminators(dial,1,3)
        self.assertEqual(landmarks['bands']['stripe'],[])
        self.assertEqual([row['tick'] for row in landmarks['bands']['key']],[3,5])
        self.assertTrue(landmarks['identifiable'])
        similarity = auto_matches(dial,['stripe','key'])
        self.assertEqual(similarity['options'][2]['bands']['stripe'],8)
        self.assertEqual(similarity['options'][2]['bands']['key'],6)

    def test_encoder_geometry_preserves_oriented_paths_at_zero(self):
        self.assertEqual(arc(6,1,8),(6,7,0,1))
        self.assertEqual(arc(0,0,8),(0,))
        self.assertEqual(directions(6,1,8),{1:3,-1:5})
        self.assertEqual(sweep(6,1,8,1),(7,0,1))
        self.assertEqual(sweep(6,1,8,-1),(5,4,3,2,1))
        self.assertEqual(sweep(6,6,8,1),())
        self.assertEqual(relative_arc(8,6,[0,1,2])['points'][-1]['nearest'],4)
        with self.assertRaisesRegex(ValueError,'direction'):
            sweep(0,3,8,0)

    def test_wrapped_zones_merge_without_double_count(self):
        selected = zones(8,[[7,1],[0,2]])
        self.assertEqual(selected,{7,0,1,2})
        limits = spans([6,7,0,1,2,3],selected)
        self.assertEqual([piece['kind'] for piece in limits],['clear','protected','clear'])
        self.assertEqual(limits[1]['ticks'],[7,0,1,2])
        self.assertEqual(limits[1]['stop_index'],5)
        self.assertEqual(zones_view(8,[[7,0]])['clear'],6)
        with self.assertRaises(ValueError):
            zones(8,[[3]])

    def test_edge_inventory_has_rising_and_falling_marker(self):
        dial = Dial.parse(booth())
        view = mark_inventory(dial,'key')
        self.assertEqual([row['tick'] for row in view['edges']],[2,3])
        self.assertEqual([row['edge'] for row in view['edges']],['rise','fall'])
        self.assertEqual(view['levels'],[dict(value=0,ticks=7),dict(value=5,ticks=1)])
        self.assertFalse(view['quiet'])
        self.assertEqual(band_contrast(dial,'key')['bright_ticks'],[2])
        self.assertEqual(len(mark_inventory(dial,'stripe')['edges']),8)
        self.assertEqual(band_contrast(dial,'stripe')['contrast'],1)
