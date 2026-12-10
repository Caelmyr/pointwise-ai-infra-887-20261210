"""Terminal controls for scanner, rig and camera operators."""

import argparse
import json
import sys
from pathlib import Path

from .board import Notebook
from .replay import benchmark, continuation, demo, fuzz
from .transport import run_server


def main():
    parser = argparse.ArgumentParser(description='Stop-motion encoder workstation')
    parser.add_argument('--journal',default='reels.json')
    commands = parser.add_subparsers(dest='command',required=True)
    commands.add_parser('demo')
    commands.add_parser('resume')
    listen = commands.add_parser('serve')
    listen.add_argument('--bind',default='127.0.0.1')
    listen.add_argument('--port',type=int,default=8080)
    raw = commands.add_parser('call')
    raw.add_argument('route')
    raw.add_argument('data',nargs='?',default='{}')
    scan = commands.add_parser('load-scan')
    scan.add_argument('reference')
    scan.add_argument('name')
    scan.add_argument('csv',type=Path)
    speed = commands.add_parser('bench')
    speed.add_argument('--count',type=int,default=1024)
    speed.add_argument('--repeat',type=int,default=7)
    speed.add_argument('--seed',type=int,default=47)
    replay = commands.add_parser('fuzz')
    replay.add_argument('--count',type=int,default=127)
    replay.add_argument('--trials',type=int,default=15)
    replay.add_argument('--seed',type=int,default=47)
    args = parser.parse_args()
    call = Notebook(args.journal)
    try:
        if args.command=='serve':
            run_server(call,args.bind,args.port)
            return 0
        if args.command=='bench':
            result = benchmark(args.count,args.repeat,args.seed)
        elif args.command=='fuzz':
            result = fuzz(args.count,args.trials,args.seed)
        elif args.command=='demo':
            result = demo(call)
        elif args.command=='resume':
            result = continuation(call)
        elif args.command=='load-scan':
            with args.csv.open(encoding='utf-8') as handle:
                result = call('/scan/from-csv',dict(name=args.name,dial=args.reference,text=handle.read(1048577)))
        else:
            payload = sys.stdin.read(2097153) if args.data=='-' else args.data
            if len(payload)>2097152:
                raise ValueError('JSON input exceeds 2 MiB')
            result = call(args.route,json.loads(payload))
    except (LookupError,ValueError,OSError) as exc:
        print(str(exc),file=sys.stderr)
        return 2
    print(json.dumps(result,ensure_ascii=False))
    return int(args.command=='fuzz' and result['passed']!=result['trials'])


if __name__=='__main__':
    raise SystemExit(main())
