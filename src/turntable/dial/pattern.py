"""Indexing and metadata for a circular encoder reference pattern."""

from dataclasses import dataclass
import re


def text_key(value):
    if not isinstance(value,str) or not re.fullmatch(r'[a-zA-Z0-9_-]{1,48}',value):
        raise ValueError('key must use 1–48 letters, digits, underscores or dashes')
    return value


def whole(value, field, lower, upper):
    if type(value) is not int or not lower<=value<=upper:
        raise ValueError(f'{field} must be an integer between {lower} and {upper}')
    return value


@dataclass(frozen=True)
class Dial:
    key: str
    steps: int
    bands: dict

    @classmethod
    def parse(cls,raw):
        steps = whole(raw['steps'],'encoder steps',3,256)
        channels = raw['bands']
        if not isinstance(channels,dict) or not 1<=len(channels)<=12:
            raise ValueError('reference has 1–12 bands')
        out = {}
        for band,values in channels.items():
            text_key(band)
            if not isinstance(values,list) or len(values)!=steps:
                raise ValueError('each band must span one full revolution')
            out[band] = tuple(whole(value,'reference intensity',-4096,4096) for value in values)
        return cls(text_key(raw['key']),steps,out)

    def json(self):
        return dict(key=self.key,steps=self.steps,bands={band:list(ticks) for band,ticks in self.bands.items()})

    def intensity(self,band,tick,offset=0):
        if band not in self.bands:
            raise ValueError('dial band is unknown')
        return self.bands[band][(tick-offset)%self.steps]

    def tick(self,value):
        return whole(value,'encoder tick',0,self.steps-1)

    def symmetry(self,selected=None):
        bands = sorted(self.bands) if selected is None else selected
        if not bands or any(band not in self.bands for band in bands):
            raise ValueError('select known bands')
        return [shift for shift in range(self.steps) if all(
            all(self.intensity(band,tick)==self.intensity(band,tick,shift) for tick in range(self.steps))
            for band in bands)]


def reference(dial,offset):
    offset = dial.tick(offset)
    return dict(dial=dial.key,offset=offset,ticks=[dict(tick=tick,bands={band:dial.intensity(band,tick,offset)
                for band in sorted(dial.bands)}) for tick in range(dial.steps)])
