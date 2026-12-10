"""Compare detector coverage with planned sweeps."""

from collections import Counter

from ..dial import arc


def sweep_report(dial,hits,first,last):
    targets = arc(first,last,dial.steps)
    counts = Counter((hit.band,hit.tick) for hit in hits if hit.weight)
    bands = []
    for name in sorted(dial.bands):
        observed = [tick for tick in targets if counts[name,tick]]
        bands.append(dict(band=name,seen=observed,missing=[tick for tick in targets if not counts[name,tick]],
                          repetitions=sum(max(0,counts[name,tick]-1) for tick in targets)))
    return dict(first=first,last=last,ticks=list(targets),bands=bands)


def compare_strength(first,last):
    weighted = []
    keys = first.keys() | last.keys()
    for label in sorted(keys):
        dot = first.get(label,{}).get('weighted_signal',0)
        end = last.get(label,{}).get('weighted_signal',0)
        a = first.get(label,{}).get('weight',0)
        b = last.get(label,{}).get('weight',0)
        weighted.append(dict(band=label,total_change=end-dot,weight_change=b-a,shared=min(a,b)))
    return weighted
