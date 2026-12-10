"""Evaluate the two paths to an encoder target and produce a basic motion tape."""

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
        output.append(dict(direction=direction,travel=length,path=list(ticks),protected=[tick for tick in ticks if tick in danger],
                           permitted=not reverse or rig.reverse,changes_direction=reverse,
                           stabilize=rig.last_step if reverse else 0,sections=sections))
    return output


def frame_numbers(pose,frame):
    frame = whole(frame,'next frame',1,2**31-1)
    if frame!=pose['frame']+1:
        raise ValueError('exposure frame must immediately follow recorded frame')
    return frame


def standard_tape(rig, calibration, pose, angle, frame):
    frame = frame_numbers(pose,frame)
    start = pose['tick']
    target = editor_tick(calibration,angle,rig)
    choices = alternatives(rig,start,target,pose['direction'])
    path = min((plan for plan in choices if plan['permitted']),key=lambda row:(row['travel'],row['changes_direction']))
    entries = [dict(command='move',tick=tick,value=path['direction']) for tick in path['path']]
    entries.extend(dict(command='hold',tick=target,value=1) for _ in range(path['stabilize']))
    entries.append(dict(command='expose',tick=target,value=frame))
    warnings = ['monitoring-overlap'] if path['protected'] and pose['light'] else []
    return dict(frame=frame,edit_tick=angle,target=target,selected=path,alternatives=choices,
                entries=entries,warnings=warnings,initial=pose.copy())


def heatmap(rig,start,prior):
    rows = []
    for target in range(rig.ticks):
        options = alternatives(rig,start,target,prior)
        for option in options:
            rows.append(dict(target=target,direction=option['direction'],steps=option['travel'],
                             protected=len(option['protected']),settling=option['stabilize'],permitted=option['permitted']))
    return dict(start=start,profile=rig.name,counts=rows)
