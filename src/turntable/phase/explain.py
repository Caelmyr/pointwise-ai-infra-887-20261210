"""Explain candidate ambiguity and compare reference fits across bands."""

from ..dial import whole
from .errors import fit_phase, moments


def report(dial,hits,first,second):
    start,end = dial.tick(first),dial.tick(second)
    contributions = []
    for (band,tick),item in moments(hits).items():
        original = dial.intensity(band,tick,start)
        changed = dial.intensity(band,tick,end)
        a,b = item.distance(original),item.distance(changed)
        if original!=changed or a!=b:
            contributions.append(dict(band=band,tick=tick,weight=item.weight,first=a,second=b,delta=b-a))
    rows = sorted(contributions,key=lambda row:(-abs(row['delta']),row['band'],row['tick']))
    return dict(first=start,second=end,places=rows,delta=sum(row['delta'] for row in rows))


def held_out(dial, hits):
    out = {}
    for band in sorted(dial.bands):
        rest = [hit for hit in hits if hit.band!=band]
        if not any(item.weight for item in rest):
            out[band] = dict(band=band,best=[],weight=0)
            continue
        view = fit_phase(dial,rest)
        out[band] = dict(band=band,best=view['best'],weight=sum(view['weight'].values()),margin=view['margin'])
    return out


def compare(first, last):
    if first['dial']!=last['dial'] or len(first['losses'])!=len(last['losses']):
        raise ValueError('loss tables use different reference dials')
    lanes = []
    for index,(a,b) in enumerate(zip(first['losses'],last['losses'])):
        if a!=b:
            lanes.append(dict(phase=index,first=a,second=b,delta=b-a))
    return dict(first=first['best'],second=last['best'],differing=lanes,
                same_minimizers=first['best']==last['best'])


def candidate_rows(dial,hits,limit):
    result = fit_phase(dial,hits)
    limit = whole(limit,'candidate count',1,dial.steps)
    ordered = sorted(range(dial.steps),key=lambda phase:(result['losses'][phase],phase))
    return [dict(offset=index,score=result['losses'][index],bands={key:loss[index] for key,loss in result['bands'].items()})
            for index in ordered[:limit]]


def residuals(dial,hits,phase,limit):
    phase = dial.tick(phase)
    limit = whole(limit,'sample limit',1,1000)
    details = []
    for row in hits:
        reference = dial.intensity(row.band,row.tick,phase)
        difference = row.signal-reference
        if row.weight and difference:
            details.append(dict(observation=row.observation,band=row.band,tick=row.tick,expected=reference,
                                signal=row.signal,weight=row.weight,residual=difference,loss=row.weight*difference**2))
    details.sort(key=lambda row:(-row['loss'],row['observation']))
    return dict(phase=phase,samples=len(details),cumulative_loss=sum(row['loss'] for row in details),largest=details[:limit])


def marginal(dial,hits,split):
    """Measure separately how an optical band narrows the possible solution."""
    if split not in dial.bands:
        raise ValueError('unknown held band')
    after = fit_phase(dial,hits)
    prior = [row for row in hits if row.band!=split]
    if not any(row.weight for row in prior):
        possible = list(range(dial.steps))
    else:
        possible = fit_phase(dial,prior)['best']
    return dict(band=split,before=possible,after=after['best'],removed=sorted(set(possible)-set(after['best'])),
                emerged=sorted(set(after['best'])-set(possible)),positive_weight=after['weight'][split])
