"""Persist the last pose and frame, and retain the original take metadata."""

from ..dial import text_key, whole
from .profile import Rig


class Reels:
    def __init__(self,state,scans):
        self.profiles = state.setdefault('rigs',{})
        self.values = state.setdefault('reels',{})
        self.scans = scans

    def register(self,data):
        dial = self.scans.dial(data['dial'])
        rig = Rig.parse(data,dial)
        if self.profiles.setdefault(rig.name,rig.json())!=rig.json():
            raise ValueError('rig profile metadata differs')
        return rig.view()

    def profile(self,name):
        name = text_key(name)
        if name not in self.profiles:
            raise ValueError('unknown rig profile')
        record = self.profiles[name]
        return Rig.parse(record,self.scans.dial(record['dial']))

    def start(self,name,rig,tick,frame,direction=1,light=True):
        name = text_key(name)
        geometry = self.profile(rig)
        tick = whole(tick,'initial encoder tick',0,geometry.ticks-1)
        frame = whole(frame,'initial frame',0,2**31-2)
        if type(direction) is not int or direction not in (-1,1) or type(light) is not bool:
            raise ValueError('initial direction and light state are invalid')
        begin = dict(tick=tick,frame=frame,direction=direction,light=light)
        record = dict(name=name,rig=rig,initial=begin,pose=begin.copy(),active_tape=None,history=[])
        current = self.values.setdefault(name,record)
        if (current['rig'],current['initial'])!=(rig,begin):
            raise ValueError('reel already starts from other conditions')
        return current

    def reel(self,name):
        name = text_key(name)
        if name not in self.values:
            raise ValueError('unknown reel')
        return self.values[name]

    def timeline(self,name,after):
        reel = self.reel(name)
        lower = whole(after,'after frame',0,2**31-1)
        return dict(reel=name,frames=[item for item in reel['history'] if item['frame']>lower],
                    last=reel['pose']['frame'],start=reel['initial']['frame'])

    def lookup(self,rig,light=None):
        self.profile(rig)
        if light is not None and type(light) is not bool:
            raise ValueError('light filter must be true or false')
        return [dict(name=name,pose=reel['pose'],count=len(reel['history'])) for name,reel in sorted(self.values.items())
                if reel['rig']==rig and (light is None or reel['pose']['light']==light)]
