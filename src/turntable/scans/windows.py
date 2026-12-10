"""Reduce overlapping scan windows to one reviewable set of observations.

Windows are scanner shards: each one carries raw observation rows and a window
identity. Reduction is a pure function of the fixed-period reference dial and
the row contents, so re-splitting, reordering or re-sending a window cannot
change the normalized observations, the effective coverage or any phase loss.
"""

from ..dial import text_key
from .observations import Hit, summary


def reduce_windows(dial, windows):
    if not isinstance(windows, list) or not 1 <= len(windows) <= 1000:
        raise ValueError('scan deposit needs 1–1000 windows')
    unique = {}
    repeated = []
    window_views = []
    raw_rows = 0
    for block in windows:
        if not isinstance(block, dict) or 'window' not in block or 'rows' not in block:
            raise ValueError('each window needs an id and a rows list')
        wid = text_key(block['window'])
        rows = block['rows']
        if not isinstance(rows, list) or not rows:
            raise ValueError(f'window {wid} must contain observations')
        if raw_rows + len(rows) > 20000:
            raise ValueError('scan contains at most 20000 observations')
        local = set()
        weight = 0
        zero_weight = 0
        for data in rows:
            hit = Hit.parse(dial, data)
            raw_rows += 1
            if hit.weight:
                weight += hit.weight
            else:
                zero_weight += 1
            previous = unique.get(hit.observation)
            if previous is None:
                unique[hit.observation] = hit
            elif previous != hit:
                raise ValueError(f'conflicting observation {hit.observation} across windows')
            else:
                repeated.append(hit.observation)
            local.add(hit.observation)
        window_views.append(dict(window=wid, rows=len(rows), weight=weight,
                                 zero_weight=zero_weight,
                                 observations=sorted(local)))
    hits = tuple(unique[key] for key in sorted(unique))
    evidence = dict(windows=window_views, raw_rows=raw_rows,
                    unique_observations=len(hits),
                    repeated_observations=sorted(set(repeated)),
                    coverage=summary(hits))
    return hits, evidence
