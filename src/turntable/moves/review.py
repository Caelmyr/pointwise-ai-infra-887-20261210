"""Inspect actual emitted command timing against rig constraints."""

from collections import Counter

from ..dial import whole
from .consumer import execute


def command_timeline(pose,entries):
    state = pose.copy()
    elapsed = 0
    for index,entry in enumerate(entries,1):
        started = elapsed
        command,value = entry['command'],entry['value']
        if command=='move':
            elapsed += 1
            state.update(tick=entry['tick'],direction=value)
        elif command=='hold':
            elapsed += value
        elif command=='light':
            state['light'] = bool(value)
        elif command=='expose':
            state['frame'] = value
        yield dict(index=index,start=started,stop=elapsed,command=command,value=value,pose=state.copy())


def tape_metrics(rig,pose,entries):
    outcome = execute(rig,pose,entries)
    timeline = list(command_timeline(pose,entries))
    operation_ticks = Counter()
    counts = Counter()
    for row in timeline:
        action = row['command']
        operation_ticks[action] += row['stop']-row['start']
        counts[action] += 1
    return dict(operation_ticks=dict(operation_ticks),operations=dict(counts),elapsed=outcome['elapsed'],
                intermediate=timeline,exposures=outcome['exposures'],alarms=outcome['incidents'])


def deadline(rig,pose,entries,budget):
    budget = whole(budget,'motor beat limit',0,10000)
    timing = tape_metrics(rig,pose,entries)
    violation = next((row for row in timing['intermediate'] if row['stop']>budget),None)
    return dict(limit=budget,elapsed=timing['elapsed'],fits=violation is None,first_overrun=violation)
