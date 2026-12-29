"""Reproduce scoped and full source checks in an isolated synthetic notebook."""
import argparse
from contextlib import contextmanager
import hashlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'skills/agent-context-planner/scripts'))
import resume_card as cards


def save(path, value):
    path.write_text(json.dumps(value), encoding='utf-8')


def sha(data):
    return hashlib.sha256(data).hexdigest()


@contextmanager
def notebook(size):
    """A reviewed result depends on a method, which depends on one set of labels."""
    if not 1 <= size <= 100:
        raise ValueError('Choose 1 to 100 files')
    with TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        bindings, requires, live = {}, {}, {}
        goal = 'Verify a local research note.'
        scope = dict(project='example', task='review', goal=goal, sources={}, read=[])
        packet = dict(reason='milestone', next='Review the result.', questions=[], effects={}, facts={})
        for i in range(size):
            name = f'item{i}'
            dep = f'source{i}'
            data = (f'Article {i} '.encode()*600)[:4096]
            filename = name+'.txt'
            (root/filename).write_bytes(data)
            scope['sources'][name] = dict(path=filename, revision='v1')
            scope['read'].append(name)
            packet['facts'][name] = dict(note=f'Observation {i}', sha256=sha(data))
            live[dep] = ('v1', sha(('approved '+name).encode()))
            bindings[name] = dict(path=filename, sha256=sha(data), dependencies={dep: live[dep]})
            requires[name] = [f'item{i+1}'] if i+1 < min(3, size) else []
        store = root/'state'
        current, card = root/'current.json', root/'card.json'
        save(current, scope)
        n = cards.journal.checkpoint(store, root, scope, packet, 0)
        args = argparse.Namespace(current=current, store=store, root=root, goal=goal)
        approved = cards.view(args, scope, n)
        save(card, approved)
        anchor = approved['anchor']
        # A real host retains both pins independently at the original evidence review.
        pin = cards.scope_pin(anchor=anchor, bindings=bindings, requires=requires)
        def reader(ids):
            return {k: live[k] for k in ids} if set(ids) <= live.keys() else None
        common = dict(root=root, store=store, current=current, card=card, expected=n, anchor=anchor,
                      goal=goal, fact='item0', bindings=bindings, read_sources=reader)
        yield common, dict(dependency_pin=pin, requires=requires), live


def measure(size):
    with notebook(size) as (common, extra, live):
        row = {'files': size}
        for name, fn, options in [('full', cards.resume_checked, {}), ('scoped', cards.resume_scoped, extra)]:
            accessed, requests = [], []
            original = cards.journal.fingerprint
            def observe(root, rel):
                accessed.append(rel)
                return original(root, rel)
            def reader(ids):
                requests.append(ids)
                return common['read_sources'](ids)
            with patch.object(cards.journal, 'fingerprint', observe):
                result = fn(**{**common, 'read_sources':reader}, **options)
            keys = size if name=='full' else min(size,3)
            if result.get('selected',{}).get('note') != 'Observation 0' or len(accessed)!=2*keys:
                raise RuntimeError('Unexpected result or read count')
            if len(requests)!=2 or any(len(r)!=keys for r in requests):
                raise RuntimeError('Unexpected upstream reads')
            row[name] = dict(file_reads=len(accessed), source_checks=sum(map(len, requests)),
                             evidence_bytes=sum((common['root']/rel).stat().st_size for rel in accessed))
        live.pop('source0')
        if cards.resume_scoped(**common, **extra).get('status')!='blocked':
            raise RuntimeError('Unexpected disclosure')
        return row


if __name__ == '__main__':
    print(json.dumps([measure(n) for n in (1,10,100)],sort_keys=True))
