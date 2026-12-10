"""Pin an explicit, reviewed phase to a scan result."""

from ..dial import text_key
from ..scans import token
from .errors import fit_phase


def certify(library,state,name,scan,offset,operator):
    key = text_key(name)
    operator = text_key(operator)
    dial, hits = library.hits(scan)
    offset = dial.tick(offset)
    fitted = fit_phase(dial,hits)
    if len(fitted['best'])!=1:
        raise ValueError('scan lacks independent localization evidence; phase is not unique')
    if offset not in fitted['best']:
        raise ValueError('reviewed offset is not a minimum for this scan')
    record = dict(id=key,scan=scan,dial=dial.key,offset=offset,operator=operator,ambiguity=fitted['best'],
                  loss=fitted['losses'][offset],source_digest=library.read(scan)['digest'])
    record['digest'] = token(record)
    book = state.setdefault('phases',{})
    if book.setdefault(key,record)!=record:
        raise ValueError('phase review already names different evidence')
    return record


def reviews(library,state,dial):
    library.dial(dial)
    results = []
    for key,review in sorted(state.get('phases',{}).items()):
        if review['dial']==dial:
            sample = library.read(review['scan'])
            results.append(dict(name=key,scan=review['scan'],offset=review['offset'],operator=review['operator'],
                                intact=review['source_digest']==sample['digest'],unique=len(review['ambiguity'])==1))
    return results
