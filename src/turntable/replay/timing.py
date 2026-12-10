"""Compare exact moments to a direct scoring oracle and measure repeated fits."""

from math import ceil
from random import Random
from statistics import median
from time import perf_counter_ns
import tracemalloc

from ..dial import whole
from ..phase import fit_phase, moments, score, score_rows
from .fixture import data_set


def benchmark(count, repeat, seed):
    repeat = whole(repeat,'timed repeats',3,50)
    dial,hits = data_set(count,seed)
    timings = []
    for _ in range(repeat):
        began = perf_counter_ns()
        recovered = fit_phase(dial,hits)
        timings.append(perf_counter_ns()-began)
    tracemalloc.start()
    try:
        fit_phase(dial,hits)
        _,peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    if recovered['losses']!=score_rows(dial,hits):
        raise AssertionError('timed estimator diverged from row oracle')
    return dict(rows=len(hits),repeat=repeat,offset=recovered['chosen'],weights=recovered['weight'],
                p50_ms=median(timings)/1e6,p95_ms=sorted(timings)[ceil(.95*repeat)-1]/1e6,
                scans_per_second=len(hits)*repeat*1e9/sum(timings),peak_bytes=peak)


def fuzz(count,trials,seed):
    trials = whole(trials,'replays',1,250)
    random = Random(seed)
    results = []
    for index in range(trials):
        trial_seed = random.randint(0,10**7)
        dial, hits = data_set(count,trial_seed)
        base = score_rows(dial,hits)
        random.shuffle(hits)
        original = fit_phase(dial,hits)
        split = random.randint(1,len(hits)-1)
        one,two = [score(dial,moments(part)) for part in (hits[:split],hits[split:])]
        composed = [a+b for a,b in zip(one['losses'],two['losses'])]
        offset = random.randrange(dial.steps)
        moved = [type(row)(row.observation,row.band,(row.tick+offset)%dial.steps,row.signal,row.weight) for row in hits]
        translated = fit_phase(dial,moved)
        results.append(dict(seed=trial_seed,trial=index,split=split,offset=offset,
                            exact=original['losses']==base==composed,
                            cyclic=translated['losses']==[base[(tick-offset)%dial.steps] for tick in range(dial.steps)]))
    return dict(seed=seed,trials=trials,cases=results,passed=sum(row['exact'] and row['cyclic'] for row in results))


def direct_profile(count,seed):
    dial,hits = data_set(count,seed)
    baseline = fit_phase(dial,hits)
    candidate = score_rows(dial,hits)
    return dict(reference=candidate,estimator=baseline['losses'],agreement=baseline['losses']==candidate,
                rows=len(hits),active_cells=len(moments(hits)),minimum=baseline['floor'])
