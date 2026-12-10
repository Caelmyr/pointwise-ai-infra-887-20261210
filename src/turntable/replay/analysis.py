"""Field diagnostics for the periodic template and observable phases."""

from ..dial import Dial, whole
from ..phase import fit_phase, score_rows
from ..scans import Hit
from .fixture import booth, data_set


def rotate_check(first,last):
    dial = Dial.parse(booth())
    first,last = dial.tick(first),dial.tick(last)
    learned = []
    for phase in (first,last):
        rows = [Hit(f'stripe-{tick}','stripe',tick,dial.intensity('stripe',tick,phase),1)
                for tick in range(dial.steps)]
        anchor = Hit('key','key',(2+phase)%dial.steps,5,1)
        broad = fit_phase(dial,rows)
        precise = fit_phase(dial,rows+[anchor])
        learned.append(dict(template_phase=phase,sole_key_weight=anchor.weight,sole_key_signal=anchor.signal,
                            key_tick=anchor.tick,stripe_candidates=broad['best'],combined=precise['best'],loss=precise['losses']))
    return dict(dial=dial.key,contrasts=learned,same_periodic_candidates=learned[0]['stripe_candidates']==learned[1]['stripe_candidates'])


def noise_profile(count,seed,maximum):
    maximum = whole(maximum,'signal disturbance',0,40)
    dial,hits = data_set(count,seed)
    uniform = [Hit(row.observation,row.band,row.tick,row.signal+(maximum if i%2 else -maximum),row.weight)
               for i,row in enumerate(hits)]
    start = fit_phase(dial,hits)
    finish = fit_phase(dial,uniform)
    direct = score_rows(dial,uniform)
    moved = [dict(offset=i,change=b-a) for i,(a,b) in enumerate(zip(start['losses'],finish['losses'])) if a!=b]
    return dict(before=start['best'],after=finish['best'],loss_delta=finish['floor']-start['floor'],
                perturbation=maximum,same_direct=direct==finish['losses'],shift=moved)


def budget_trial(count,width,seed):
    width = whole(width,'scan batch width',1,20000)
    dial,hits = data_set(count,seed)
    baseline = score_rows(dial,hits)
    joined = [0]*dial.steps
    batches = []
    for index in range(0,len(hits),width):
        data = hits[index:index+width]
        current = score_rows(dial,data)
        for k,value in enumerate(current):
            joined[k] += value
        batches.append(dict(offset=index,rows=len(data),minimum=min(current),weight=sum(row.weight for row in data)))
    return dict(count=len(hits),width=width,equal=joined==baseline,loss=joined,batches=batches)


def loss_slopes(count,seed):
    dial,hits = data_set(count,seed)
    report = fit_phase(dial,hits)
    edges = []
    for index,current in enumerate(report['losses']):
        following = report['losses'][(index+1)%dial.steps]
        edges.append(dict(first=index,last=(index+1)%dial.steps,slope=following-current))
    return dict(seed=seed,slopes=edges,closed=sum(row['slope'] for row in edges)==0,lowest=report['best'])
