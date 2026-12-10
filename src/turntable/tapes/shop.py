"""Bind a saved tape to a reel pose and record exactly what executed."""

from ..dial import text_key, whole
from ..moves import blackout_windows, execute, standard_tape
from .program import decode, description, diff, encode


class Shop:
    def __init__(self,state,reels):
        self.tapes = state.setdefault('tapes',{})
        self.calibrations = state.setdefault('phases',{})
        self.reels = reels

    def compile(self,name,reel,phase,angle,frame):
        name = text_key(name)
        if phase not in self.calibrations:
            raise ValueError('unknown phase review')
        calibration = self.calibrations[phase]
        shot = self.reels.reel(reel)
        request = dict(reel=reel,phase=phase,angle=angle,frame=frame)
        if name in self.tapes:
            old = self.tapes[name]
            if old['input']!=request:
                raise ValueError('tape name belongs to other creative input')
            return old
        rig = self.reels.profile(shot['rig'])
        output = standard_tape(rig,calibration,shot['pose'],angle,frame)
        source = encode(output['entries'])
        self.tapes[name] = dict(name=name,input=request,phase_digest=calibration['digest'],plan=output,
                                source=source,tape=description(source),execution=None)
        return self.tapes[name]

    def fetch(self,name):
        name = text_key(name)
        if name not in self.tapes:
            raise ValueError('unknown production tape')
        return self.tapes[name]

    def download(self,name):
        row = self.fetch(name)
        return row['tape'] | dict(name=name,csv=row['source'],warnings=row['plan']['warnings'])

    def estimate(self,name):
        tape = self.fetch(name)
        reel = self.reels.reel(tape['input']['reel'])
        rig = self.reels.profile(reel['rig'])
        state = tape['plan']['initial']
        return execute(rig,state,decode(tape['source']))

    def run(self,name,digest):
        tape = self.fetch(name)
        if digest!=tape['tape']['digest']:
            raise ValueError('control tape checksum does not match')
        if tape['execution'] is not None:
            return tape['execution']
        shot = self.reels.reel(tape['input']['reel'])
        if shot['pose']!=tape['plan']['initial']:
            raise ValueError('reel pose changed after tape compile')
        rig = self.reels.profile(shot['rig'])
        result = execute(rig,shot['pose'],decode(tape['source']))
        records = result['exposures']
        if len(records)!=1 or records[0]['frame']!=tape['input']['frame']:
            raise ValueError('tape exposure does not match booked frame')
        if result['incidents']:
            raise ValueError('tape crossed a protected tick with the monitoring light on')
        if not result['final']['light']:
            raise ValueError('tape left the monitoring light off before the exposure')
        for row in records:
            shot['history'].append(row | dict(tape=name,digest=digest))
        shot['pose'] = result['final']
        shot['active_tape'] = name
        tape['execution'] = result | dict(tape=name,blackout=blackout_windows(result))
        return tape['execution']

    def audit(self,name,received):
        tape = self.fetch(name)
        return dict(name=name,expected_digest=tape['tape']['digest'],received_digest=description(received)['digest']) | diff(tape['source'],received)

    def queue(self,reel,limit):
        self.reels.reel(reel)
        limit = whole(limit,'tape limit',1,500)
        ordered = sorted((tape for tape in self.tapes.values() if tape['input']['reel']==reel),
                         key=lambda tape:(tape['input']['frame'],tape['name']))[:limit]
        return [dict(name=tape['name'],frame=tape['input']['frame'],state='done' if tape['execution'] else 'compiled',
                     digest=tape['tape']['digest']) for tape in ordered]
