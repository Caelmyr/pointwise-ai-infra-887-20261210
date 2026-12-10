"""Create known angular references and play rehearsals through the application."""

from random import Random

from ..dial import Dial, whole
from ..scans import Hit


def booth():
    return dict(key='spinner',steps=8,bands=dict(stripe=[1,0,1,0,1,0,1,0],key=[0,0,5,0,0,0,0,0]))


def truth(offset):
    dial = Dial.parse(booth())
    return [dict(observation=f'{band}-{tick}',band=band,tick=tick,signal=dial.intensity(band,tick,offset),weight=1)
            for band in dial.bands for tick in range(dial.steps)]


def demo(context):
    context('/dial/install',booth())
    context('/scan/deposit',dict(name='picture-scan',dial='spinner',rows=truth(1)))
    phase = context('/phase/review',dict(name='reel-reference',scan='picture-scan',offset=1,operator='operator'))
    context('/rig/register',dict(name='floor',dial='spinner',restrictions=[[0,0]],stabilize=2))
    context('/reel/start',dict(name='feature',rig='floor',tick=1,frame=19))
    context('/tape/compile',dict(name='first-plate',reel='feature',phase=phase['id'],angle=2,frame=20))
    tape = context('/tape/download',dict(name='first-plate'))
    execution = context('/tape/execute',dict(name='first-plate',digest=tape['digest']))
    return dict(phase=phase['offset'],tape=tape,execution=execution,ledger=context('/reel/read',dict(name='feature')))


def data_set(count,seed):
    count = whole(count,'samples',1,20000)
    generator = Random(seed)
    dial = Dial.parse(booth())
    bands = list(dial.bands)
    offset = generator.randrange(dial.steps)
    generated = []
    for index in range(count):
        point = generator.randrange(dial.steps)
        band = generator.choice(bands)
        signal = dial.intensity(band,point,offset)+generator.randrange(-2,3)
        weight = generator.randrange(0,21)
        generated.append(Hit(f'measure{index}',band,point,signal,weight))
    generated.append(Hit('key-evidence','key',(2+offset)%dial.steps,5,100))
    return dial,generated
