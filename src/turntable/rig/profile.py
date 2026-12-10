"""Kinematic station profile and its current lens-side constraints."""

from dataclasses import dataclass

from ..dial import text_key, whole, zones, zones_view


@dataclass(frozen=True)
class Rig:
    name: str
    dial: str
    ticks: int
    restrictions: tuple
    last_step: int
    blackout: bool
    reverse: bool

    @classmethod
    def parse(cls,data,dial):
        if dial.key!=data['dial']:
            raise ValueError('profile dial disagrees with reference')
        arcs = data.get('restrictions',[])
        zones(dial.steps,arcs)
        blackout = data.get('blackout',True)
        reverse = data.get('reverse',True)
        if type(blackout) is not bool or type(reverse) is not bool:
            raise ValueError('motion allowances must be boolean')
        return cls(text_key(data['name']),dial.key,dial.steps,tuple(tuple(pair) for pair in arcs),
                   whole(data.get('stabilize',0),'reverse settling beats',0,60),blackout,reverse)

    def json(self):
        return dict(name=self.name,dial=self.dial,restrictions=[list(pair) for pair in self.restrictions],
                    stabilize=self.last_step,blackout=self.blackout,reverse=self.reverse)

    def guarded(self):
        return zones(self.ticks,list(self.restrictions))

    def view(self):
        return self.json() | dict(zone_view=zones_view(self.ticks,list(self.restrictions)))


def editor_tick(calibration, edit_angle, rig):
    if rig.dial!=calibration['dial']:
        raise ValueError('calibration belongs to a different dial')
    angle = whole(edit_angle,'storyboard tick',0,rig.ticks-1)
    return (angle+calibration['offset'])%rig.ticks
