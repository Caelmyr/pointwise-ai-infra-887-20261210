"""Simulate motion, light and exposure from actual control tape instructions."""

from ..dial import whole


def execute(rig, pose, entries):
    state = pose.copy()
    elapsed = 0
    guarded = rig.guarded()
    camera = []
    alarms = []
    adjustments = []
    settling = 0
    for index,row in enumerate(entries,1):
        command, tick, value = row['command'],row['tick'],row['value']
        tick = whole(tick,'encoder pulse tick',0,rig.ticks-1)
        if command=='move':
            if type(value) is not int or value not in (-1,1):
                raise ValueError('motion pulse must use direction -1 or 1')
            if tick!=(state['tick']+value)%rig.ticks:
                raise ValueError('nonadjacent encoder pulse')
            if value!=state['direction']:
                if not rig.reverse:
                    raise ValueError('rig cannot reverse under this profile')
                settling = rig.last_step
            state.update(tick=tick,direction=value)
            elapsed += 1
            if tick in guarded and state['light']:
                alarms.append(dict(row=index,tick=tick,reason='light-through-zone'))
        elif tick!=state['tick']:
            raise ValueError('stationary action has another tick')
        elif command=='hold':
            beats = whole(value,'settling beats',1,60)
            elapsed += beats
            settling = max(0,settling-beats)
        elif command=='light':
            if type(value) is not int or value not in (0,1):
                raise ValueError('light value must be zero or one')
            if value==0 and not rig.blackout:
                raise ValueError('rig cannot interrupt monitoring')
            state['light'] = bool(value)
            adjustments.append(dict(row=index,tick=tick,on=bool(value),elapsed=elapsed))
        elif command=='expose':
            if type(value) is not int or value!=state['frame']+1:
                raise ValueError('tape attempts to skip or replay an exposure')
            if settling:
                raise ValueError('exposure before backlash stabilizes')
            if not state['light']:
                raise ValueError('exposure while monitoring is off')
            state['frame'] = value
            camera.append(dict(row=index,frame=value,tick=tick,elapsed=elapsed,light=state['light']))
        else:
            raise ValueError(f'unknown control command {command}')
    return dict(final=state,elapsed=elapsed,exposures=camera,incidents=alarms,light_events=adjustments)


def blackout_windows(execution):
    first = None
    windows = []
    for event in execution['light_events']:
        if not event['on'] and first is None:
            first = event['elapsed']
        if event['on'] and first is not None:
            windows.append(dict(start=first,stop=event['elapsed'],ticks=event['elapsed']-first,resumed=True))
            first = None
    if first is not None:
        stop = execution['elapsed']
        windows.append(dict(start=first,stop=stop,ticks=stop-first,resumed=False))
    return windows
