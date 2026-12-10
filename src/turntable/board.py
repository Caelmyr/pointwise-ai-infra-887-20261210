"""Document-based workstation journal and public operations."""

from contextlib import contextmanager
import fcntl
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

from .dial import auto_matches, band_contrast, discriminators, mark_inventory, reference, relative_arc
from .moves import alternatives, heatmap
from .phase import candidate_rows, certify, compare, fit_phase, held_out, marginal, report, residuals, reviews
from .replay import budget_trial, direct_profile, noise_profile, rotate_check, loss_slopes
from .rig import Reels, camera_sheet, checkpoints, editor_progress, inspection
from .scans import Library, csv_decode, csv_encode, weak_sectors, sweep_report, compare_strength
from .tapes import Shop, reconcile, spool, time_budget, time_sheet


class Board:
    def __init__(self,state):
        self.state = state
        self.library = library = Library(state)
        self.reels = reels = Reels(state,library)
        self.shop = shop = Shop(state,reels)
        self.routes = {
            '/dial/contrast': (False,lambda key,band: band_contrast(library.dial(key),band)),
            '/reel/sheet': (False,lambda name: camera_sheet(reels,name)),
            '/diagnostics/gradient': (False,loss_slopes),
            '/dial/edges': (False,lambda key,band: mark_inventory(library.dial(key),band)),
            '/dial/autocheck': (False,lambda key,bands: auto_matches(library.dial(key),bands)),
            '/dial/relative': (False,lambda key,origin,ticks: relative_arc(library.dial(key).steps,origin,ticks)),
            '/scan/sweep': (False,lambda name,first,last: self.scan_op(sweep_report,name,first,last)),
            '/scan/strength': (False,lambda first,last: compare_strength(library.read(first)['bands'],library.read(last)['bands'])),
            '/phase/residual': (False,lambda name,offset,limit: self.scan_op(residuals,name,offset,limit)),
            '/phase/contribution': (False,lambda name,band: self.scan_op(marginal,name,band)),
            '/phase/review-log': (False,lambda dial: reviews(library,state,dial)),
            '/reel/inspection': (False,lambda name: inspection(reels,name)),
            '/reel/checkpoints': (False,lambda name,stops: checkpoints(reels,name,stops)),
            '/reel/progress': (False,lambda name,frame: editor_progress(reels.reel(name),frame)),
            '/tape/report': (False,lambda name: time_sheet(shop,name)),
            '/tape/budget': (False,lambda name,limit: time_budget(shop,name,limit)),
            '/tape/reconcile': (False,lambda name: reconcile(shop,name)),
            '/tape/spool': (False,lambda reel: spool(shop,reel)),
            '/diagnostics/ambiguity': (False,rotate_check),
            '/diagnostics/disturbance': (False,noise_profile),
            '/diagnostics/batches': (False,budget_trial),
            '/dial/install': (True,lambda **body: library.install(body)),
            '/dial/map': (False,lambda key,offset: reference(library.dial(key),offset)),
            '/dial/markers': (False,lambda key,first,second: discriminators(library.dial(key),first,second)),
            '/dial/symmetries': (False,lambda key,bands=None: library.dial(key).symmetry(bands)),
            '/scan/deposit': (True,library.put),
            '/scan/deposit-windows': (True,lambda **body: library.put_windows(body['name'],body['dial'],body['windows'])),
            '/scan/reduce': (False,lambda dial,windows: library.reduce(dial,windows)),
            '/scan/from-csv': (True,lambda name,dial,text: library.put(name,dial,csv_decode(text))),
            '/scan/csv': (False,lambda name: dict(csv=csv_encode(library.hits(name)[1]))),
            '/scan/read': (False,library.read),
            '/scan/overlap': (False,library.compare),
            '/scan/list': (False,library.listing),
            '/scan/gaps': (False,lambda name,minimum=1: self.scan_op(weak_sectors,name,minimum)),
            '/phase/loss': (False,lambda name: self.scan_op(fit_phase,name)),
            '/phase/alternatives': (False,lambda name,limit: self.scan_op(candidate_rows,name,limit)),
            '/phase/explain': (False,lambda name,first,second: self.scan_op(report,name,first,second)),
            '/phase/holdout': (False,lambda name: self.scan_op(held_out,name)),
            '/phase/compare': (False,lambda first,second: compare(self.scan_op(fit_phase,first),self.scan_op(fit_phase,second))),
            '/phase/review': (True,lambda **args: certify(library,state,**args)),
            '/rig/register': (True,lambda **body: reels.register(body)),
            '/rig/read': (False,lambda name: reels.profile(name).view()),
            '/rig/paths': (False,lambda name,start,target,prior: alternatives(reels.profile(name),start,target,prior)),
            '/rig/sweep-matrix': (False,lambda name,start,prior: heatmap(reels.profile(name),start,prior)),
            '/reel/start': (True,reels.start),
            '/reel/read': (False,reels.reel),
            '/reel/ledger': (False,reels.timeline),
            '/reel/list': (False,reels.lookup),
            '/tape/compile': (True,shop.compile),
            '/tape/read': (False,shop.fetch),
            '/tape/download': (False,shop.download),
            '/tape/simulate': (False,shop.estimate),
            '/tape/execute': (True,shop.run),
            '/tape/audit': (False,shop.audit),
            '/tape/queue': (False,shop.queue),
            '/diagnostics/parity': (False,direct_profile),
        }

    def scan_op(self,processor,name,*args):
        return processor(*self.library.hits(name),*args)

    def dispatch(self,route,body=None):
        if route=='/routes':
            return False,dict(paths=sorted(self.routes))
        if route=='/healthz':
            return False,dict(ok=True)
        if route not in self.routes:
            raise LookupError('operation is unknown')
        if body is None:
            body = {}
        if not isinstance(body,dict):
            raise ValueError('operation data must be a JSON object')
        saving,action = self.routes[route]
        try:
            return saving,action(**body)
        except (KeyError,TypeError,AttributeError) as exc:
            raise ValueError(f'invalid operation data: {exc}') from exc


class Notebook:
    def __init__(self,path):
        self.path = Path(path) if path!=':memory:' else None
        self.current = {}

    @contextmanager
    def lock(self):
        if self.path is None:
            yield self.current
            return
        mutex = self.path.with_name(self.path.name+'.lock')
        with mutex.open('a') as handle:
            fcntl.flock(handle,fcntl.LOCK_EX)
            try:
                state = json.loads(self.path.read_text()) if self.path.exists() else {}
                yield state
            finally:
                fcntl.flock(handle,fcntl.LOCK_UN)

    def __call__(self,route,body=None):
        with self.lock() as state:
            changed,data = Board(state).dispatch(route,body)
            if changed and self.path:
                self.flush(state)
            return data

    def flush(self,state):
        temp = None
        try:
            with NamedTemporaryFile(mode='w',dir=self.path.parent,prefix='.'+self.path.name,delete=False) as target:
                temp = Path(target.name)
                json.dump(state,target,separators=(',',':'),sort_keys=True)
                target.flush()
                os.fsync(target.fileno())
            temp.replace(self.path)
            fd = os.open(self.path.parent,os.O_RDONLY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            if temp is not None:
                temp.unlink(missing_ok=True)
