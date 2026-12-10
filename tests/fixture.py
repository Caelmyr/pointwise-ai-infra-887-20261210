import unittest

from turntable.board import Notebook
from turntable.replay import booth, truth


class Sample(unittest.TestCase):
    def setUp(self):
        self.call = Notebook(':memory:')
        self.call('/dial/install',booth())

    def scan(self,offset=1,name='aligned',only=None):
        rows = [row for row in truth(offset) if only is None or row['band']==only]
        return self.call('/scan/deposit',dict(name=name,dial='spinner',rows=rows))

    def phase(self,scan='aligned',offset=1,name='cal'):
        return self.call('/phase/review',dict(name=name,scan=scan,offset=offset,operator='checker'))

    def rig(self,**settings):
        data = dict(name='floor',dial='spinner',restrictions=[[0,0]],stabilize=2) | settings
        return self.call('/rig/register',data)

    def reel(self,name='take',**settings):
        return self.call('/reel/start',dict(name=name,rig='floor',tick=1,frame=19) | settings)

    def setup_tape(self):
        self.scan()
        self.phase()
        self.rig()
        self.reel()

    def compile(self,name='one',**settings):
        return self.call('/tape/compile',dict(name=name,reel='take',phase='cal',angle=2,frame=20) | settings)
