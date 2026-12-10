from pathlib import Path
from tempfile import TemporaryDirectory

from turntable.board import Notebook
from turntable.replay import booth, truth
from turntable.tapes import decode, description, diff, encode
from fixture import Sample


class TestTapes(Sample):
    def setUp(self):
        super().setUp()
        self.setup_tape()

    def test_tape_bytes_contain_real_motor_pulses_and_exposure(self):
        saved = self.compile()
        record = self.call('/tape/download',dict(name='one'))
        self.assertEqual(record['csv'],'command,tick,value\nmove,2,1\nmove,3,1\nexpose,3,20\n')
        commands = decode(record['csv'])
        self.assertEqual(commands,saved['plan']['entries'])
        self.assertEqual(encode(commands),record['csv'])
        self.assertEqual(description(record['csv'])['digest'],record['digest'])
        self.assertEqual(record['commands'],dict(move=2,expose=1))
        self.assertEqual(record['frames'],[20])

    def test_audit_reports_changed_tool_pulse_without_executing(self):
        saved = self.compile()
        altered = saved['source'].replace('move,2,1','move,2,-1')
        review = self.call('/tape/audit',dict(name='one',received=altered))
        self.assertFalse(review['same'])
        self.assertNotEqual(review['expected_digest'],review['received_digest'])
        self.assertEqual(review['changes'][0]['row'],2)
        self.assertEqual(review['changes'][0]['received']['value'],-1)
        self.assertEqual(self.call('/reel/read',dict(name='take'))['pose']['frame'],19)
        self.assertTrue(diff(saved['source'],saved['source'])['same'])

    def test_reconciliation_requires_real_execution_and_retry_is_idempotent(self):
        item = self.compile()
        nomination = dict(name='one',digest=item['tape']['digest'])
        self.assertFalse(self.call('/tape/reconcile',dict(name='one'))['complete'])
        with self.assertRaisesRegex(ValueError,'checksum'):
            self.call('/tape/execute',nomination | {'digest':'other'})
        applied = self.call('/tape/execute',nomination)
        self.assertEqual(self.call('/tape/execute',nomination),applied)
        complete = self.call('/tape/reconcile',dict(name='one'))
        self.assertTrue(complete['complete'])
        self.assertEqual(complete['observed'],[20])
        self.assertEqual(self.call('/reel/read',dict(name='take'))['history'][0]['frame'],20)

    def test_tape_for_old_pose_is_rejected_even_with_matching_checksum(self):
        item = self.compile('first')
        alternate = self.compile('alternate',angle=3)
        backlog = self.call('/tape/spool',dict(reel='take'))
        self.assertEqual(backlog['frames'][0]['compiled'],['alternate','first'])
        self.call('/tape/execute',dict(name='first',digest=item['tape']['digest']))
        with self.assertRaisesRegex(ValueError,'pose changed'):
            self.call('/tape/execute',dict(name='alternate',digest=alternate['tape']['digest']))
        backlog = self.call('/tape/spool',dict(reel='take'))
        self.assertEqual(backlog['frames'][0]['completed'],['first'])
        self.assertEqual(self.call('/reel/read',dict(name='take'))['pose']['tick'],3)

    def test_actual_command_time_sheet_explains_overrun(self):
        self.compile()
        budget = self.call('/tape/budget',dict(name='one',limit=1))
        self.assertEqual(budget['elapsed'],2)
        self.assertFalse(budget['fits'])
        self.assertEqual(budget['first_overrun']['index'],2)
        report = self.call('/tape/report',dict(name='one'))
        self.assertEqual(report['operation_ticks'],dict(move=2,expose=0))
        self.assertEqual(report['intermediate'][-1]['pose']['frame'],20)
        self.assertEqual(report['exposures'][0]['tick'],3)
        self.assertEqual(report['alarms'],[])

    def test_atomic_journal_reopens_compiled_and_executed_tapes(self):
        with TemporaryDirectory() as tmp:
            path = str(Path(tmp)/'production.json')
            app = Notebook(path)
            app('/dial/install',booth())
            app('/scan/deposit',dict(dial='spinner',name='test',rows=truth(1)))
            app('/phase/review',dict(name='ph',scan='test',offset=1,operator='op'))
            app('/rig/register',dict(name='set',dial='spinner'))
            app('/reel/start',dict(name='shot',rig='set',tick=1,frame=19))
            app('/tape/compile',dict(name='tape',reel='shot',phase='ph',angle=2,frame=20))
            other = Notebook(path)
            file = other('/tape/download',dict(name='tape'))
            done = other('/tape/execute',dict(name='tape',digest=file['digest']))
            third = Notebook(path)
            self.assertEqual(third('/tape/execute',dict(name='tape',digest=file['digest'])),done)
            self.assertEqual(third('/reel/read',dict(name='shot'))['pose']['frame'],20)
            self.assertEqual(third('/tape/download',dict(name='tape')),file)

    def test_two_concurrent_consumers_record_only_one_frame(self):
        from concurrent.futures import ThreadPoolExecutor

        with TemporaryDirectory() as tmp:
            original = self.compile()
            path = Path(tmp)/'concurrent.json'
            Notebook(str(path)).flush(self.call.current)
            params = dict(name='one',digest=original['tape']['digest'])
            with ThreadPoolExecutor(max_workers=2) as pool:
                pair = [pool.submit(Notebook(str(path)),'/tape/execute',params) for _ in range(2)]
                first,last = [result.result(timeout=2) for result in pair]
            self.assertEqual(first,last)
            reel = Notebook(str(path))('/reel/read',dict(name='take'))
            self.assertEqual(len(reel['history']),1)
            self.assertEqual(reel['history'][0]['frame'],20)
            self.assertEqual(reel['pose']['tick'],3)

    def test_tape_parser_rejects_truncated_record_or_non_integer_motion(self):
        invalid = [('command,tick,value\nmove,2\n','bad tape row 2'),
                   ('command,tick,value\nexpose,3,last\n','non-integer tape row 2'),
                   ('action,step,value\nmove,3,1\n','unexpected tape columns')]
        for text, message in invalid:
            with self.subTest(text=text),self.assertRaisesRegex(ValueError,message):
                decode(text)
        data = self.compile()
        first = data['source']
        trimmed = first.removesuffix('expose,3,20\n')
        result = diff(first,trimmed)
        self.assertEqual(result['changes'][0]['row'],4)
        self.assertIsNone(result['changes'][0]['received'])
        self.assertEqual(result['received'],2)
