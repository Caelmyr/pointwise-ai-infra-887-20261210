"""Compute exact rotational loss from per-band, per-tick integer moments."""

from collections import defaultdict
from dataclasses import dataclass


@dataclass(frozen=True)
class Signal:
    weight: int = 0
    total: int = 0
    square: int = 0

    def then(self, other):
        return Signal(self.weight+other.weight,self.total+other.total,self.square+other.square)

    def distance(self,value):
        return self.square-2*value*self.total+value**2*self.weight


def moments(hits):
    cells = defaultdict(Signal)
    for hit in hits:
        if hit.weight:
            key = hit.band,hit.tick
            event = Signal(hit.weight,hit.weight*hit.signal,hit.weight*hit.signal**2)
            cells[key] = cells[key].then(event)
    return dict(cells)


def score(dial, cells):
    band_losses = {band:[0]*dial.steps for band in dial.bands}
    weight = {band:0 for band in dial.bands}
    support = {band:0 for band in dial.bands}
    for (band,tick),item in cells.items():
        row = band_losses[band]
        for phase in range(dial.steps):
            row[phase] += item.distance(dial.intensity(band,tick,phase))
        weight[band] += item.weight
        support[band] += 1
    phases = [sum(item[index] for item in band_losses.values()) for index in range(dial.steps)]
    return dict(dial=dial.key,losses=phases,bands=band_losses,weight=weight,support=support)


def peak(likelihood):
    losses = likelihood['losses']
    if not any(likelihood['weight'].values()):
        raise ValueError('phase scan has no positive weight')
    lowest = min(losses)
    ties = [phase for phase,value in enumerate(losses) if value==lowest]
    higher = min((value for value in losses if value>lowest),default=None)
    return likelihood | dict(best=ties,chosen=ties[0] if len(ties)==1 else None,
                             floor=lowest,margin=higher-lowest if higher is not None else None)


def fit_phase(dial,hits):
    return peak(score(dial,moments(hits)))


def score_rows(dial, hits):
    through = [0]*dial.steps
    for hit in hits:
        for index in range(dial.steps):
            miss = dial.intensity(hit.band,hit.tick,index)-hit.signal
            through[index] += hit.weight*miss*miss
    return through
