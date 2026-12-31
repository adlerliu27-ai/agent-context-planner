"""Measure local reads and fresh-process latency on synthetic checkpoint histories."""
import argparse
from collections import Counter
from contextlib import redirect_stdout
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from statistics import median
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns
from types import SimpleNamespace
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/agent-context-planner/scripts'
sys.path.insert(0, str(SCRIPTS))
import continuity as journal
import handoff
import resume_card

REPEATS = 3


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


def write(path, doc):
    data = (json.dumps(doc, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    with path.open('xb') as f:
        f.write(data)


def build(home, size):
    """Save a real beginning and end. Generate the interior in linear time."""
    require(type(size) is int and 4 <= size <= 1000, 'size must be 4..1000')
    home.mkdir()
    files, store = home / 'files', home / 'state'
    files.mkdir()
    task = dict(project='manuals', task='handbook', goal='Check the guide and its index.')
    graph = {'raw': [], 'outline': ['raw'], 'guide': ['outline'], 'terms': [], 'index': ['terms']}
    sources, facts = {}, {}
    for key in graph:
        path = files / (key + '.txt')
        data = f'Example {key} draft A.\n'.encode()
        path.write_bytes(data)
        sources[key] = dict(path=path.name, revision='v1')
        facts[key] = dict(sha256=sha256(data).hexdigest(), note='Synthetic observation ' + key)
    current = dict(**task, sources=sources, read=list(graph))
    write(home / 'current.json', current)
    steps = [dict(produces=['raw','terms'], inputs=[]),
             dict(produces=['outline'], inputs=['raw']),
             dict(produces=['guide'], inputs=['outline']),
             dict(produces=['index'], inputs=['terms'])]
    write(home / 'export.json', dict(schema='acp-workflow-1', tasks=[dict(**task, steps=steps)]))

    # No external operation takes place. Its receipt is an artificial test value.
    packet = dict(reason='before_effect', next='Check the receipt.', effects={'send': {'status': 'pending'}},
                  questions=[], facts=facts)
    n = journal.checkpoint(store, files, current, packet, 0)
    packet.update(reason='after_effect', effects={'send': dict(status='confirmed', receipt='demo_receipt')})
    n = journal.checkpoint(store, files, current, packet, n, expected=n)
    packet.update(reason='milestone', next='Review the index.')
    n = journal.checkpoint(store, files, current, packet, n, expected=n)
    require(n == 3, 'unexpected base')
    snapshots = journal._directory(store, current)
    receipts = journal._receipt_dir(store, current)
    prior = journal._digest(journal.read_doc(receipts / '00000003.json'))
    for i in range(4, size + 1):
        packet['next'] = f'Check synthetic index entry {i:08d}.'
        if i == size:
            # Only the real checkpoint writer and card reader accept the final chain.
            n = journal.checkpoint(store, files, current, packet, i - 1, expected=i - 1)
            break
        snapshot = dict(current, **packet)
        envelope = dict(generation=i, snapshot=snapshot, checksum=journal._digest([i, snapshot]))
        receipt = journal._receipt(current, envelope, prior)
        prior = journal._digest(receipt)
        write(snapshots / f'{i:08d}.json', envelope)
        write(receipts / f'{i:08d}.json', receipt)
    require(n == size, 'incomplete synthetic history')
    args = SimpleNamespace(store=store, root=files, current=home/'current.json', goal=current['goal'])
    card = resume_card.view(args, current, size)
    write(home / 'card.json', card)
    write(home / 'review.json', dict(schema='acp-review-1', **task, generation=size,
                                    anchor=card['anchor'], requires=graph))
    return sha256((home / 'review.json').read_bytes()).hexdigest()


def category(path):
    if path.parts[0] == 'files':
        return 'evidence'
    if 'checkpoints' in path.parts:
        return 'snapshots'
    if '.receipts' in path.parts:
        return 'receipts'
    if path.name == '.receipt-mode':
        return 'marker'
    require(path.name in {'current.json', 'card.json', 'review.json', 'export.json'}, 'unclassified input')
    return 'controls'


class Reader:
    """Count payload returned to Python, including file_digest's readinto calls."""
    def __init__(self, stream, counters, label):
        self.stream = stream
        self.counters = counters
        self.label = label

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stream.close()

    def read(self, *args, **kwargs):
        data = self.stream.read(*args, **kwargs)
        self.counters[self.label] += len(data.encode('utf-8') if isinstance(data, str) else data)
        return data

    def readinto(self, target):
        n = self.stream.readinto(target)
        self.counters[self.label] += n or 0
        return n

    def __getattr__(self, name):
        return getattr(self.stream, name)


def count(home, argv, expected):
    accesses, sizes = Counter(), Counter()
    original = Path.open

    def open_counted(path, *args, **kwargs):
        mode = args[0] if args else kwargs.get('mode', 'r')
        require(mode in ('r', 'rt', 'rb'), 'unexpected write')
        relative = path.absolute().relative_to(home)
        accesses[relative] += 1
        return Reader(original(path, *args, **kwargs), sizes, category(relative))

    buf = BytesIO()
    with patch.object(Path, 'open', open_counted), redirect_stdout(SimpleNamespace(buffer=buf)):
        rc = handoff.main(argv)
    require(rc == 0 and buf.getvalue() == expected, 'instrumented and fresh-process results differ')
    sources = {str(p.name): n for p, n in accesses.items() if category(p) == 'evidence'}
    require(sources == {'index.txt': 2, 'terms.txt': 2}, 'unexpected evidence scope')
    return accesses, sizes


def inventory(home):
    return {f.relative_to(home): (f.stat().st_mtime_ns, sha256(f.read_bytes()).digest())
            for f in home.rglob('*') if f.is_file()}


def measure(size):
    """Warm up, count separately, then time three uninstrumented CLI processes."""
    with TemporaryDirectory(prefix='acp-h-') as temp:
        home = Path(temp).resolve() / 'study'
        pin = build(home, size)
        before = inventory(home)
        argv = ['resume', '--bundle', str(home), '--pin', pin, '--fact', 'index']
        cmd = [sys.executable, '-I', '-X', 'utf8', '-B', '-S', SCRIPTS / 'handoff.py', *argv]

        def invoke():
            start = perf_counter_ns()
            proc = subprocess.run(cmd, cwd=home, capture_output=True, stdin=subprocess.DEVNULL, timeout=180)
            elapsed_ms = (perf_counter_ns() - start) / 1e6
            require(proc.returncode == 0 and not proc.stderr, 'resume CLI failed')
            return proc.stdout, round(elapsed_ms, 3)

        expected, _ = invoke()
        reply = json.loads(expected)
        require(reply['decision'] == 'ready' and reply['generation'] == size and reply['fact'] == 'index'
                and reply['checked'] == 2 and reply['excluded'] == 3 and reply['effects']['skip'] == 1
                and reply['writes'] == 0 and reply['execute'] is False, 'incorrect resume')
        accesses, sizes = count(home, argv, expected)
        history = [accesses[p] for p in before if category(p) in ('snapshots','receipts')]
        require(len(history) == 2 * size and min(history) > 0 and len(set(history)) == 1,
                'incomplete or uneven chain coverage')
        durations = []
        for _ in range(REPEATS):
            raw, elapsed = invoke()
            require(raw == expected, 'repeated resume changed output')
            durations.append(elapsed)
        require(before == inventory(home), 'the fixture changed')
        return dict(generation=size, history_scans=history[0], logical_bytes=dict(sizes),
                    total_logical_bytes=sum(sizes.values()), file_opens=sum(accesses.values()),
                    output_bytes=len(expected), cli_ms=durations, median_ms=median(durations))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sizes', nargs='+', type=int, default=[10, 100, 1000],
                        help='Up to three distinct sizes between 4 and 1000.')
    parser.add_argument('--json', action='store_true')
    options = parser.parse_args()
    if not (len(set(options.sizes)) == len(options.sizes) <= 3 and all(4 <= n <= 1000 for n in options.sizes)):
        parser.error('Select one to three distinct sizes from 4 to 1000.')
    rows = [measure(n) for n in options.sizes]
    if options.json:
        print(json.dumps(dict(python=sys.version.split()[0], platform=sys.platform, repeats=REPEATS,
                              rows=rows, timing='Warm cache, fresh CLI, includes startup',
                              scope='Logical read bytes. No physical disk, model token or quota measurement.'),
                         sort_keys=True))
        return
    print('Generation  Scans  Snapshots  Receipts  Marker  Controls  Evidence  Total bytes  Output B  Median ms')
    for row in rows:
        b = row['logical_bytes']
        print(f"{row['generation']:>10} {row['history_scans']:>6} {b['snapshots']:>10} {b['receipts']:>9} "
              f"{b['marker']:>7} {b['controls']:>9} {b['evidence']:>9} {row['total_logical_bytes']:>12} "
              f"{row['output_bytes']:>9} {row['median_ms']:>10.3f}")
    print('Logical bytes read by Python. Three fresh-process timings include startup after warm-up.')
    print('No model calls. These measurements cannot estimate tokens or quota.')


if __name__ == '__main__':
    main()
