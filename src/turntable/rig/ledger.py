"""Audit the actual sequence of captured frames and staging checkpoints."""

from ..dial import text_key, whole


def editor_progress(reel, frame):
    frame = whole(frame,'target frame',reel['initial']['frame'],2**31-1)
    captured = {row['frame']:row for row in reel['history']}
    occupied = reel['initial']['frame']
    missing = []
    for index in sorted(key for key in captured if key<=frame):
        if index>occupied+1:
            missing.append([occupied+1,index])
        occupied = index
    if occupied<frame:
        missing.append([occupied+1,frame+1])
    return dict(reel=reel['name'],target=frame,last=reel['pose']['frame'],missing=missing,
                take_count=sum(key<=frame for key in captured),through=reel['pose']['frame']>=frame and not missing)


def inspection(reels,name):
    reel = reels.reel(name)
    geometry = reels.profile(reel['rig'])
    view = editor_progress(reel,reel['pose']['frame'])
    rows = []
    prior = reel['initial']['frame']
    for recorded in reel['history']:
        actual = recorded['frame']
        if actual!=prior+1:
            rows.append(dict(issue='order',frame=actual,previous=prior))
        if not 0<=recorded['tick']<geometry.ticks:
            rows.append(dict(issue='outside-dial',frame=actual,tick=recorded['tick']))
        if not recorded['light']:
            rows.append(dict(issue='exposed-without-light',frame=actual))
        prior = actual
    if reel['pose']['frame']!=prior:
        rows.append(dict(issue='pose-frame',actual=reel['pose']['frame'],recorded=prior))
    return view | dict(issues=rows,valid=not rows and view['through'])


def checkpoints(reels,name,stops):
    reel = reels.reel(name)
    if not isinstance(stops,list) or len(stops)>500:
        raise ValueError('checkpoints must be a list of at most 500 frame numbers')
    exact = {row['frame']:row for row in reel['history']}
    summaries = []
    for frame in stops:
        frame = whole(frame,'frame number',0,2**31-1)
        row = exact.get(frame)
        if row:
            summaries.append(dict(frame=frame,origin='tape',tick=row['tick'],tape=text_key(row['tape'])))
        elif frame==reel['initial']['frame']:
            summaries.append(dict(frame=frame,origin='preloaded',tick=reel['initial']['tick'],tape=None))
        else:
            summaries.append(dict(frame=frame,origin='unknown',tick=None,tape=None))
    return dict(reel=name,checkpoints=summaries)


def camera_sheet(reels,name):
    reel = reels.reel(name)
    totals = {}
    for row in reel['history']:
        counts = totals.setdefault(row['tick'],dict(first=row['frame'],last=row['frame'],takes=0))
        counts['takes'] += 1
        counts['last'] = row['frame']
    return dict(reel=name,reused_positions=[tick for tick,record in sorted(totals.items()) if record['takes']>1],
                positions=[dict(tick=tick,**record) for tick,record in sorted(totals.items())])
