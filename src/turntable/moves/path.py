"""Evaluate the two paths to an encoder target and produce a motion tape.

The compiled tape is the artifact that is actually downloaded and executed, so
the machine constraints are satisfied by the emitted commands themselves:

* a monitoring light that is on is switched off before any move pulse enters a
  protected tick and is switched back on before the exposure;
* reversing direction emits the rig's full backlash settling hold before the
  shutter may fire;
* an exposure is only ever emitted while monitoring is on and settled.

Two field dispositions are allowed. ``blackout`` keeps the shortest travel but
interrupts monitoring across the protected run; ``reverse`` keeps the light on
but takes the longer way around and pays the backlash holds. The shortest
feasible disposition is selected; a rig that permits neither refuses to
compile instead of emitting a tape the simulator would record an incident for.
"""

from ..dial import directions, spans, sweep, whole
from ..rig import editor_tick


def alternatives(rig,start,target,prior):
    if type(prior) is not int or prior not in (-1,1):
        raise ValueError('previous direction must be -1 or 1')
    lengths = directions(start,target,rig.ticks)
    danger = rig.guarded()
    output = []
    for direction,length in lengths.items():
        ticks = sweep(start,target,rig.ticks,direction)
        sections = spans(ticks,danger)
        reverse = direction!=prior and length>0
        protected = [tick for tick in ticks if tick in danger]
        permitted = not reverse or rig.reverse
        # A protected crossing is only safe when the rig may black the light
        # out; otherwise that disposition is not physically allowed.
        blackout_required = bool(protected)
        feasible = permitted and (not blackout_required or rig.blackout)
        disposition = 'reverse' if reverse else 'continue'
        output.append(dict(direction=direction,travel=length,path=list(ticks),protected=protected,
                           permitted=permitted,changes_direction=reverse,
                           stabilize=rig.last_step if reverse else 0,sections=sections,
                           blackout_required=blackout_required,feasible=feasible,
                           disposition=disposition))
    return output


def frame_numbers(pose,frame):
    frame = whole(frame,'next frame',1,2**31-1)
    if frame!=pose['frame']+1:
        raise ValueError('exposure frame must immediately follow recorded frame')
    return frame


def plan_schedule(rig,pose,path):
    """Emit concrete light/move/hold commands that keep the guard zone dark."""
    guarded = rig.guarded()
    entries = []
    light_on = pose['light']
    blacked_out = False
    current = pose['tick']
    for tick in path['path']:
        if tick in guarded and light_on:
            entries.append(dict(command='light',tick=current,value=0))
            light_on = False
            blacked_out = True
        entries.append(dict(command='move',tick=tick,value=path['direction']))
        current = tick
        if tick not in guarded and not light_on:
            entries.append(dict(command='light',tick=tick,value=1))
            light_on = True
    target = path['path'][-1] if path['path'] else pose['tick']
    entries.extend(dict(command='hold',tick=target,value=1) for _ in range(path['stabilize']))
    if not light_on:
        entries.append(dict(command='light',tick=target,value=1))
        light_on = True
    return entries, blacked_out


def standard_tape(rig, calibration, pose, angle, frame):
    frame = frame_numbers(pose,frame)
    start = pose['tick']
    target = editor_tick(calibration,angle,rig)
    choices = alternatives(rig,start,target,pose['direction'])
    allowed = [plan for plan in choices if plan['feasible']]
    if not allowed:
        raise ValueError('no path can keep the monitoring light safe with this rig profile')
    path = min(allowed,key=lambda row:(row['travel'],row['changes_direction']))
    entries, blacked_out = plan_schedule(rig,pose,path)
    entries.append(dict(command='expose',tick=target,value=frame))
    warnings = []
    if blacked_out:
        warnings.append('monitoring-blackout-through-protected-zone')
    if path['changes_direction']:
        warnings.append('reverse-backlash-settling')
    return dict(frame=frame,edit_tick=angle,target=target,selected=path,alternatives=choices,
                disposition=('blackout' if blacked_out else path['disposition']),
                entries=entries,warnings=warnings,initial=pose.copy())


def heatmap(rig,start,prior):
    rows = []
    for target in range(rig.ticks):
        options = alternatives(rig,start,target,prior)
        for option in options:
            rows.append(dict(target=target,direction=option['direction'],steps=option['travel'],
                             protected=len(option['protected']),settling=option['stabilize'],
                             permitted=option['permitted'],blackout_required=option['blackout_required'],
                             feasible=option['feasible']))
    return dict(start=start,profile=rig.name,counts=rows)
