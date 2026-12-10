"""Read simulated timings and exposure receipts alongside the tape file."""

from ..moves import deadline, tape_metrics
from .program import decode


def time_sheet(shop,name):
    tape = shop.fetch(name)
    reel = shop.reels.reel(tape['input']['reel'])
    rig = shop.reels.profile(reel['rig'])
    return dict(tape=name) | tape_metrics(rig,tape['plan']['initial'],decode(tape['source']))


def time_budget(shop,name,limit):
    tape = shop.fetch(name)
    reel = shop.reels.reel(tape['input']['reel'])
    rig = shop.reels.profile(reel['rig'])
    return dict(tape=name) | deadline(rig,tape['plan']['initial'],decode(tape['source']),limit)


def reconcile(shop,name):
    tape = shop.fetch(name)
    reel = shop.reels.reel(tape['input']['reel'])
    expected = tape['tape']['frames']
    digest = tape['tape']['digest']
    coverage = [item for item in reel['history'] if item['tape']==name]
    observed = [row['frame'] for row in coverage]
    actual_digests = sorted({item['digest'] for item in coverage})
    complete = observed==expected and actual_digests==[digest]
    return dict(name=name,expected=expected,observed=observed,complete=complete,digest=digest,actual=actual_digests)


def spool(shop,reel):
    records = shop.queue(reel,500)
    groups = {}
    for row in records:
        data = groups.setdefault(row['frame'],dict(frame=row['frame'],compiled=[],completed=[]))
        key = 'completed' if row['state']=='done' else 'compiled'
        data[key].append(row['name'])
    return dict(reel=reel,files=len(records),frames=list(groups.values()))
