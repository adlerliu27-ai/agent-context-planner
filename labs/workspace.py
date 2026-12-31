"""Follow a claim across partitions in an entirely fictional research notebook."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/agent-context-planner/scripts'
sys.path.insert(0, str(SCRIPTS))
import continuity as journal
import resume_card
import workspace as planner

SOURCE_COUNT = 241
CLAIM = {'s000', 's100', 's200', 's201'}
INDEX = {'s219', 's220'}
TARGET = 's201'
OTHER = 's220'
ORIGINAL = 's000'
MOVED = 'archive/已归档 reading.txt'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def encode(doc):
    return (json.dumps(doc, ensure_ascii=False, indent=2) + '\n').encode('utf-8')


def setup(home):
    """Create fake project metadata, the reviewed evidence and three real journals."""
    identity = dict(project='reading', task='notebook', goal='Check the fictional transit report.')
    descriptions = {
        0: 'Fictional survey: 12 out of 20 trips were on time.',
        100: '阅读笔记：20 次行程中 12 次准时。',
        200: 'On-time rate = 12 / 20.',
        201: 'Summary: 60% of the sampled trips were on time.',
        219: 'Appendix terms: bus, train.',
        220: 'Glossary index: two terms.',
    }
    dependencies = {100: ['s000'], 200: ['s100'], 201: ['s200'], 220: ['s219']}
    files = home / 'files'
    files.mkdir()
    metadata, steps = {}, []
    for i in range(SOURCE_COUNT):
        key = f's{i:03}'
        path = files / f'{key}.txt'
        path.write_bytes(descriptions.get(i, f'Fictional note {i}').encode('utf-8'))
        metadata[key] = dict(path=path.name, revision='v1')
        steps.append(dict(produces=[key], inputs=dependencies.get(i, [])))
    # Adapt an existing step list, without inheriting permission to read any file.
    host = dict(schema='acp-workflow-1', tasks=[dict(**identity, steps=steps)])
    items = list(metadata.items())
    shards = [encode(dict(**identity, sources=dict(items[i:i+100]), read=[]))
              for i in range(0, len(items), 100)]
    raw = planner.merge_workflow(encode(host), shards)
    (home / 'export.json').write_bytes(raw)
    suggestion = planner.draft(home)
    assignments = suggestion['assignments']
    drafts = planner.partition_inputs(raw, assignments)
    require(not suggestion['unknown'] and len(drafts) == 3, 'unexpected dependencies')
    # The exercise has a known answer. In a real project an independent reviewer
    # must check every relation and explicitly authorize the selected sources.
    expected = {f's{i:03}': dict(metadata[f's{i:03}'], requires=dependencies.get(i, []))
                for i in range(SOURCE_COUNT)}
    require(json.loads(raw)['sources'] == expected, 'unexpected inventory')
    require(all(assignments[f's{i:03}'] == f'p{i//100+1:03}' for i in range(SOURCE_COUNT)),
            'partition assignment changed')
    approved = dict(schema='acp-catalog-1', **identity, parts={},
                    sources={k: dict(v, part=assignments[k]) for k, v in expected.items()})
    store = home / 'state' / identity['task']
    for part, scope in drafts.items():
        require(scope['read'] == [], 'a draft granted access')
        scope['read'] = list(scope['sources'])
        current = home / (part + '.json')
        current.write_bytes(encode(scope))
        facts = {k: dict(sha256=journal.fingerprint(files, row['path']), note='Synthetic observation.')
                 for k, row in scope['sources'].items()}
        packet = dict(reason='complete', next=None, effects={}, questions=[], facts=facts)
        n = journal.checkpoint(store, files, scope, packet, 0)
        args = SimpleNamespace(current=current, root=files, store=store, goal=scope['goal'])
        card = resume_card.view(args, scope, n)
        approved['parts'][part] = dict(generation=n, anchor=card['anchor'])
    (home / 'review.json').write_bytes(encode(approved))
    return approved


def permit(home, approved, epoch, *, move=False, revoked=False, withdrawn=False, limited=False):
    """Mint a digest ONLY for these controlled fixtures. Actual permits come from the host."""
    read = set(approved['sources'])
    if revoked or withdrawn:
        read.remove(ORIGINAL)
    record = dict(schema='acp-access-1', epoch=epoch,
                  review_sha256=sha256(encode(approved)).hexdigest(),
                  export_sha256=sha256((home / 'export.json').read_bytes()).hexdigest(),
                  read=sorted(read), history=['p003'] if limited else sorted(approved['parts']),
                  withdrawn=[ORIGINAL] if withdrawn else [],
                  moves={ORIGINAL: MOVED} if move else {})
    raw = encode(record)
    (home / 'permit.json').write_bytes(raw)
    return sha256(raw).hexdigest()


def run():
    results = []
    with TemporaryDirectory(prefix='acp-w-') as temp:
        home = Path(temp).resolve()
        approved = setup(home)
        paths = {row['path']: k for k, row in approved['sources'].items()}
        original = planner.fingerprint

        def inspect(label, pin, fact, expected, ids=(), affected=0):
            reads = Counter()

            def observe(folder, relative, cache):
                reads[paths[relative]] += 1
                return original(folder, relative, cache)

            options = ['resume', '--bundle', str(home), '--pin', pin]
            if fact:
                options.extend(['--fact', fact])
            output = BytesIO()
            with patch.object(planner, 'fingerprint', observe), redirect_stdout(SimpleNamespace(buffer=output)):
                rc = planner.main(options)
            reply = json.loads(output.getvalue())
            decision = reply['decision']
            require((rc, decision) == expected and reply['writes'] == 0 and reply['execute'] is False,
                    label + ': wrong decision')
            require(reads == Counter({k: 2 for k in ids}), label + ': unexpected evidence access')
            require(reply.get('affected', 0) == affected, label + ': wrong impact')
            parts = {approved['sources'][k]['part'] for k in ids}
            require(reply.get('partitions_checked', 0) == len(parts), label + ': wrong partition set')
            results.append(dict(case=label, decision=decision, reason=reply['reason'],
                                partitions=len(parts), distinct=len(reads),
                                fingerprints=sum(reads.values()), affected=affected))

        ready, review, blocked = (0, 'ready'), (3, 'review'), (3, 'blocked')
        first = permit(home, approved, 1)
        inspect('whole', first, None, ready, approved['sources'])
        inspect('claim', first, TARGET, ready, CLAIM)
        inspect('glossary', first, OTHER, ready, INDEX)

        source = home / 'files' / MOVED
        source.parent.mkdir()
        (home / 'files/s000.txt').rename(source)
        paths[MOVED] = paths.pop('s000.txt')
        live = json.loads((home / 'export.json').read_bytes())
        live['sources'][ORIGINAL]['path'] = MOVED
        (home / 'export.json').write_bytes(encode(live))
        unreviewed = permit(home, approved, 2)
        inspect('move_pending', unreviewed, TARGET, review, affected=4)
        moved = permit(home, approved, 3, move=True)
        inspect('move_approved', moved, TARGET, ready, CLAIM)
        inspect('old_pin', first, TARGET, blocked)

        original_text = source.read_bytes()
        source.write_bytes(b'Fictional survey correction: 10 out of 20 trips were on time.')
        inspect('correction', moved, TARGET, review, CLAIM, 4)
        inspect('glossary_after_correction', moved, OTHER, ready, INDEX)
        source.write_bytes(original_text)

        restricted = permit(home, approved, 4, revoked=True)
        inspect('access_revoked', restricted, TARGET, review, affected=4)
        retired = permit(home, approved, 5, withdrawn=True)
        inspect('withdrawn', retired, TARGET, review, affected=4)
        inspect('glossary_after_withdrawal', retired, OTHER, ready, INDEX)
        limited = permit(home, approved, 6, move=True, limited=True)
        inspect('history_denied', limited, TARGET, review, affected=4)
        inspect('permitted_history', limited, OTHER, ready, INDEX)
    return dict(sources=SOURCE_COUNT, partitions=3, cases=results)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--json', action='store_true')
    options = p.parse_args()
    data = run()
    if options.json:
        print(json.dumps(data, sort_keys=True))
        return
    print('Fictional transit report | 241 sources | 3 partitions')
    print('Case                         Decision   Parts  Files  Hashes  Reason')
    for r in data['cases']:
        print(f"{r['case']:<28} {r['decision']:<10} {r['partitions']:>5} {r['distinct']:>6} "
              f"{r['fingerprints']:>7}  {r['reason']}")
    print('Files count evidence only. Check the primary task separately before acting.')


if __name__ == '__main__':
    main()
