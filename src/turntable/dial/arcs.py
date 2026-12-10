"""Machine ticks, oriented sweeps and closed ranges, including wraparound."""

from itertools import groupby

from .pattern import whole


def arc(first,last,modulus):
    first = whole(first,'range start',0,modulus-1)
    last = whole(last,'range stop',0,modulus-1)
    width = (last-first)%modulus
    return tuple((first+hop)%modulus for hop in range(width+1))


def directions(start,end,modulus):
    start,end = [whole(value,'encoder tick',0,modulus-1) for value in (start,end)]
    return {1:(end-start)%modulus,-1:(start-end)%modulus}


def sweep(start,end,modulus,direction):
    direction = whole(direction,'direction',-1,1)
    sizes = directions(start,end,modulus)
    if direction not in sizes:
        raise ValueError('motion direction must be -1 or 1')
    return tuple((start+direction*step)%modulus for step in range(1,sizes[direction]+1))


def zones(modulus, bounds):
    covered = set()
    if not isinstance(bounds,list) or len(bounds)>modulus:
        raise ValueError('zones must be a bounded list of encoder tick pairs')
    for pair in bounds:
        if not isinstance(pair,(tuple,list)) or len(pair)!=2:
            raise ValueError('zone must contain two encoder ticks')
        covered.update(arc(*pair,modulus))
    return covered


def spans(ticks,covered):
    rows = []
    cursor = 0
    for protected,group in groupby(ticks,key=covered.__contains__):
        sweep_ticks = tuple(group)
        finish = cursor+len(sweep_ticks)
        rows.append(dict(kind='protected' if protected else 'clear',start_index=cursor,stop_index=finish,
                         entry=sweep_ticks[0],exit=sweep_ticks[-1],ticks=list(sweep_ticks)))
        cursor = finish
    return rows


def zones_view(modulus,bounds):
    covered = zones(modulus,bounds)
    return dict(modulus=modulus,coverage=len(covered),clear=modulus-len(covered),runs=spans(range(modulus),covered))


def relative_arc(modulus,anchor,ticks):
    origin = whole(anchor,'relative origin',0,modulus-1)
    points = []
    for value in ticks:
        tick = whole(value,'encoder tick',0,modulus-1)
        forward = (tick-origin)%modulus
        backward = (origin-tick)%modulus
        signed = forward if forward<=backward else -backward
        points.append(dict(tick=tick,forward=forward,backward=backward,nearest=signed))
    return dict(origin=origin,points=points)
