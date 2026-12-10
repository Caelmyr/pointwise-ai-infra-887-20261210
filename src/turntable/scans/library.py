"""Keep immutable radial scans alongside the reference they use."""

import hashlib
import json

from ..dial import Dial, text_key
from .observations import Hit, crosscheck, screen, summary
from .windows import reduce_windows


def token(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


class Library:
    def __init__(self,state):
        self.dials = state.setdefault('dials',{})
        self.scans = state.setdefault('scans',{})

    def install(self,body):
        dial = Dial.parse(body)
        prior = self.dials.setdefault(dial.key,dial.json())
        if prior!=dial.json():
            raise ValueError('dial reference cannot be overwritten')
        return prior

    def dial(self,name):
        name = text_key(name)
        if name not in self.dials:
            raise ValueError('unknown reference dial')
        return Dial.parse(self.dials[name])

    def put(self,name,dial,rows):
        name = text_key(name)
        reference = self.dial(dial)
        hits = screen(reference,rows)
        stored = dict(dial=dial,rows=[item.json() for item in hits])
        stored['digest'] = token(stored)
        if self.scans.setdefault(name,stored)!=stored:
            raise ValueError('scan ID already holds other data')
        return self.read(name)

    def put_windows(self,name,dial,windows):
        """Reduce overlapping/unequal windows, then store the canonical scan."""
        name = text_key(name)
        reference = self.dial(dial)
        hits, evidence = reduce_windows(reference,windows)
        stored = dict(dial=dial,rows=[item.json() for item in hits],
                      windows=dict(window_count=len(evidence['windows']),
                                   raw_rows=evidence['raw_rows'],
                                   repeated_observations=evidence['repeated_observations']))
        stored['digest'] = token(stored)
        if self.scans.setdefault(name,stored)!=stored:
            raise ValueError('scan ID already holds other data')
        return self.read(name) | dict(reduction=evidence)

    def reduce(self,dial,windows):
        reference = self.dial(dial)
        hits, evidence = reduce_windows(reference,windows)
        return dict(dial=dial,**evidence)

    def hits(self,name):
        name = text_key(name)
        if name not in self.scans:
            raise ValueError('unknown scan file')
        saved = self.scans[name]
        dial = self.dial(saved['dial'])
        return dial,[Hit.parse(dial,row) for row in saved['rows']]

    def read(self,name):
        dial,hits = self.hits(name)
        return dict(name=name,dial=dial.key,digest=self.scans[name]['digest'],samples=len(hits),bands=summary(hits))

    def compare(self,first,second):
        ref,hits = self.hits(first)
        other,second_hits = self.hits(second)
        if other!=ref:
            raise ValueError('scan references differ')
        return crosscheck(hits,second_hits)

    def listing(self,dial):
        self.dial(dial)
        return [self.read(name) for name,item in sorted(self.scans.items()) if item['dial']==dial]
