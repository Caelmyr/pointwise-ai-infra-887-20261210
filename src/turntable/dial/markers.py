"""Inspect which encoder ticks can discriminate a phase pair."""


def discriminators(dial,first,second):
    first,second = dial.tick(first),dial.tick(second)
    matrix = {}
    for name in sorted(dial.bands):
        rows = []
        for tick in range(dial.steps):
            a,b = dial.intensity(name,tick,first),dial.intensity(name,tick,second)
            if a!=b:
                rows.append(dict(tick=tick,first=a,second=b,difference=b-a))
        matrix[name] = rows
    return dict(first=first,second=second,bands=matrix,
                identifiable=any(matrix.values()))


def mark_inventory(dial, band):
    """Locate rising and falling mark boundaries around the encoder ring."""
    if band not in dial.bands:
        raise ValueError('unknown band')
    stops = []
    levels = {}
    for tick in range(dial.steps):
        before = dial.intensity(band,tick-1)
        at = dial.intensity(band,tick)
        levels[at] = levels.get(at,0)+1
        if before!=at:
            stops.append(dict(tick=tick,before=before,after=at,edge='rise' if at>before else 'fall'))
    return dict(band=band,edges=stops,levels=[dict(value=key,ticks=count) for key,count in sorted(levels.items())],
                quiet=not stops)


def auto_matches(dial,bands):
    if not isinstance(bands,list) or not bands or len(set(bands))!=len(bands):
        raise ValueError('select a list of distinct bands')
    for name in bands:
        if name not in dial.bands:
            raise ValueError('unknown dial band')
    options = []
    for shift in range(dial.steps):
        by_band = {}
        for name in bands:
            count = sum(dial.intensity(name,tick)==dial.intensity(name,tick,shift) for tick in range(dial.steps))
            by_band[name] = count
        options.append(dict(offset=shift,matching=sum(by_band.values()),bands=by_band))
    return dict(positions=dial.steps*len(bands),options=options)


def band_contrast(dial,band):
    if band not in dial.bands:
        raise ValueError('unknown band')
    values = dial.bands[band]
    low,high = min(values),max(values)
    positions = [i for i,value in enumerate(values) if value==high]
    return dict(band=band,minimum=low,maximum=high,contrast=high-low,bright_ticks=positions)
