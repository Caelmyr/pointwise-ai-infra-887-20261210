"""Serialize and inspect a machine-readable control tape."""

from collections import Counter
import csv
from hashlib import sha256
import io

FIELDS = ('command','tick','value')


def encode(entries):
    text = io.StringIO(newline='')
    writer = csv.DictWriter(text,fieldnames=FIELDS,lineterminator='\n')
    writer.writeheader()
    writer.writerows(entries)
    return text.getvalue()


def decode(text):
    if not isinstance(text,str) or len(text)>65536:
        raise ValueError('tape exceeds 64 KiB')
    records = csv.DictReader(io.StringIO(text,newline=''))
    if tuple(records.fieldnames or ())!=FIELDS:
        raise ValueError('unexpected tape columns')
    commands = []
    for index,row in enumerate(records,2):
        if None in row or any(value is None for value in row.values()):
            raise ValueError(f'bad tape row {index}')
        try:
            commands.append(dict(command=row['command'],tick=int(row['tick']),value=int(row['value'])))
        except ValueError as exc:
            raise ValueError(f'non-integer tape row {index}') from exc
    return commands


def description(text):
    rows = decode(text)
    counts = Counter(row['command'] for row in rows)
    frames = [row['value'] for row in rows if row['command']=='expose']
    return dict(rows=len(rows),commands=dict(counts),digest=sha256(text.encode()).hexdigest(),frames=frames)


def diff(expected,observed):
    a,b = map(decode,(expected,observed))
    changes = []
    for i in range(max(len(a),len(b))):
        before,after = [rows[i] if i<len(rows) else None for rows in (a,b)]
        if before!=after:
            changes.append(dict(row=i+2,expected=before,received=after))
    return dict(same=not changes,changes=changes,expected=len(a),received=len(b))
