"""Validate and normalize encoder samples from a scan fixture."""

from collections import Counter
from dataclasses import asdict, dataclass
import csv
import io

from ..dial import text_key, whole


@dataclass(frozen=True, slots=True)
class Hit:
    observation: str
    band: str
    tick: int
    signal: int
    weight: int

    @classmethod
    def parse(cls, dial, data):
        key = text_key(data['observation'])
        band = text_key(data['band'])
        if band not in dial.bands:
            raise ValueError('scan band is absent from dial template')
        return cls(key,band,dial.tick(data['tick']),whole(data['signal'],'intensity',-4096,4096),
                   whole(data.get('weight',1),'confidence',0,5000))

    def json(self):
        return asdict(self)


FIELDS = ('observation','band','tick','signal','weight')


def csv_decode(text):
    if not isinstance(text,str) or len(text)>1048576:
        raise ValueError('scanner CSV exceeds 1 MiB')
    rows = csv.DictReader(io.StringIO(text,newline=''))
    if tuple(rows.fieldnames or ())!=FIELDS:
        raise ValueError('unexpected scanner header')
    captures = []
    for line,row in enumerate(rows,2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f'wrong scanner CSV width at line {line}')
        try:
            for field in FIELDS[2:]:
                row[field] = int(row[field])
        except ValueError as exc:
            raise ValueError(f'bad integer on scanner CSV line {line}') from exc
        captures.append(row)
    return captures


def csv_encode(hits):
    target = io.StringIO(newline='')
    writer = csv.DictWriter(target,fieldnames=FIELDS,lineterminator='\n')
    writer.writeheader()
    writer.writerows(hit.json() for hit in hits)
    return target.getvalue()


def screen(dial, rows):
    if not isinstance(rows,list) or not 1<=len(rows)<=20000:
        raise ValueError('scan contains 1–20000 observations')
    found = {}
    for data in rows:
        hit = Hit.parse(dial,data)
        old = found.setdefault(hit.observation,hit)
        if old!=hit:
            raise ValueError(f'conflicting observation {hit.observation}')
    return tuple(found[key] for key in sorted(found))


def summary(hits):
    groups = {}
    for hit in hits:
        data = groups.setdefault(hit.band,dict(seen=0,weight=0,weighted_signal=0,ticks=set(),zero=0))
        data['seen'] += 1
        data['weight'] += hit.weight
        data['weighted_signal'] += hit.signal*hit.weight
        if hit.weight:
            data['ticks'].add(hit.tick)
        else:
            data['zero'] += 1
    return {name:data | dict(ticks=sorted(data['ticks'])) for name,data in sorted(groups.items())}


def crosscheck(left,right):
    a,b = [{hit.observation:hit for hit in side} for side in (left,right)]
    shared = sorted(a.keys() & b.keys())
    duplicates = [key for key in shared if a[key]==b[key]]
    different = [dict(id=key,first=a[key].json(),second=b[key].json()) for key in shared if a[key]!=b[key]]
    return dict(repeated=duplicates,conflicts=different,only_left=sorted(a.keys()-b.keys()),only_right=sorted(b.keys()-a.keys()))


def weak_sectors(dial,hits,minimum):
    minimum = whole(minimum,'minimum observations',1,20000)
    counts = Counter((hit.band,hit.tick) for hit in hits if hit.weight)
    return {band:[dict(tick=tick,count=counts[band,tick]) for tick in range(dial.steps)
                  if counts[band,tick]<minimum] for band in dial.bands}
