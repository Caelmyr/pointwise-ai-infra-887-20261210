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


def stripe_rows(offset):
    """The periodic stripe band alone; it cannot name an absolute phase."""
    dial = Dial.parse(booth())
    return [dict(observation=f'stripe-{tick}',band='stripe',tick=tick,
                 signal=dial.intensity('stripe',tick,offset),weight=1) for tick in range(dial.steps)]


def key_hit(offset, tag):
    dial = Dial.parse(booth())
    tick = (2+offset)%dial.steps
    return dict(observation=f'key-{tag}',band='key',tick=tick,signal=5,weight=1)


def continuation(context):
    """Full field workflow: window reduction, two-round chain, frame 21 plate.

    Returns a read-back bundle covering the frame-21 tape, its simulated action
    order, restart/retry idempotency and both allowed field dispositions.
    """
    context('/dial/install',booth())

    # --- Round A: stripe band plus a single key observation at encoded tick 3.
    stripe_a = stripe_rows(1)
    anchor_a = key_hit(1,'a')
    # Two overlapping, unequal windows; the anchor is re-sent in a neighbour.
    windows_a = [
        dict(window='w1',rows=stripe_a[:5]),
        dict(window='w2',rows=stripe_a[5:]+[anchor_a]),
        dict(window='w3',rows=[anchor_a,stripe_a[6]]),
    ]
    context('/scan/deposit-windows',dict(name='round-a',dial='spinner',windows=windows_a))
    reduced_a = context('/scan/reduce',dict(dial='spinner',windows=windows_a))
    # Re-split into different, out-of-order shards; reduction must be identical.
    windows_a_reshard = [
        dict(window='p2',rows=list(reversed(stripe_a[4:]))),
        dict(window='p1',rows=stripe_a[:4]+[anchor_a]),
        dict(window='p3',rows=[anchor_a]),
    ]
    reshaped_a = context('/scan/reduce',dict(dial='spinner',windows=windows_a_reshard))
    stripe_only = context('/scan/deposit',dict(name='round-a-stripe',dial='spinner',rows=stripe_a))
    stripe_loss = context('/phase/loss',dict(name='round-a-stripe'))
    phase_a = context('/phase/review',dict(name='phase-a',scan='round-a',offset=1,operator='operator'))

    # --- Round B: same stripes, single key observation now at encoded tick 5.
    stripe_b = stripe_rows(3)
    anchor_b = key_hit(3,'b')
    windows_b = [
        dict(window='q1',rows=stripe_b[:6]+[anchor_b]),
        dict(window='q2',rows=[anchor_b]+stripe_b[6:]),
    ]
    context('/scan/deposit-windows',dict(name='round-b',dial='spinner',windows=windows_b))
    reduced_b = context('/scan/reduce',dict(dial='spinner',windows=windows_b))
    reshaped_b = context('/scan/reduce',dict(dial='spinner',
                                            windows=[dict(window='z',rows=stripe_b+[anchor_b])]))
    phase_b = context('/phase/review',dict(name='phase-b',scan='round-b',offset=3,operator='operator'))
    comparison = context('/phase/compare',dict(first='round-a',second='round-b'))

    # --- Frame 21: resumed shot, tick 6, clockwise, edit angle 0, guard tick 0.
    context('/rig/register',dict(name='floor',dial='spinner',restrictions=[[0,0]],stabilize=2))
    context('/reel/start',dict(name='feature',rig='floor',tick=6,frame=20,direction=1,light=True))
    context('/tape/compile',dict(name='plate-21',reel='feature',phase=phase_a['id'],angle=0,frame=21))
    tape = context('/tape/download',dict(name='plate-21'))
    sheet = context('/tape/report',dict(name='plate-21'))
    execution = context('/tape/execute',dict(name='plate-21',digest=tape['digest']))
    # Retry after a service restart: same frame must expose exactly once.
    retried = context('/tape/execute',dict(name='plate-21',digest=tape['digest']))
    ledger = context('/reel/ledger',dict(name='feature',after=20))
    reconciliation = context('/tape/reconcile',dict(name='plate-21'))

    # Alternative disposition: rig that must not black out, so it reverses and
    # waits two backlash beats while keeping the monitoring light on.
    context('/rig/register',dict(name='no-blackout',dial='spinner',restrictions=[[0,0]],
                                 stabilize=2,blackout=False))
    context('/reel/start',dict(name='feature-reverse',rig='no-blackout',tick=6,frame=20,
                               direction=1,light=True))
    context('/tape/compile',dict(name='plate-21-reverse',reel='feature-reverse',
                                 phase=phase_a['id'],angle=0,frame=21))
    reverse_tape = context('/tape/download',dict(name='plate-21-reverse'))
    reverse_run = context('/tape/execute',dict(name='plate-21-reverse',
                                               digest=reverse_tape['digest']))

    return dict(stripe_ambiguity=stripe_loss['best'],
                round_a=dict(reduction=reduced_a,reshard=reshaped_a,phase=phase_a['offset']),
                round_b=dict(reduction=reduced_b,reshard=reshaped_b,phase=phase_b['offset']),
                phase_compare=comparison,
                tape=tape,time_sheet=sheet,execution=execution,retry=retried,
                ledger=ledger,reconciliation=reconciliation,
                reverse=dict(tape=reverse_tape,execution=reverse_run),
                stripe_samples=stripe_only['samples'])
