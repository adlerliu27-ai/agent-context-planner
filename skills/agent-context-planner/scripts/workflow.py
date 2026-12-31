"""Explicit local workflow preview. No action runner, credential access or state writer."""
import argparse
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuity as journal
import resume_card as cards
import workflow_graph as graph

MAX_BYTES = 1024 * 1024
REVIEW = {'schema', 'project', 'task', 'goal', 'generation', 'anchor', 'requires'}
TASK = {'project', 'task', 'goal'}


class Pause(Exception):
    def __init__(self, reason):
        super().__init__(reason)
        self.reason = reason


def check(value, reason):
    if not value:
        raise Pause(reason)


def result(decision, reason, **extra):
    data = dict(decision=decision, reason=reason, ready=[], affected=[], effects={},
                preview_only=True, execute=False)
    data.update(extra)
    return data


def raw(path, limit=MAX_BYTES):
    p = journal._checked_base(Path(path))
    check(p.is_file() and p.stat().st_nlink == 1, 'unsafe_input')
    with p.open('rb') as f:
        data = f.read(limit + 1)
    check(0 < len(data) <= limit, 'input_size')
    return data


def decode(data):
    obj = json.loads(data.decode('utf-8'), object_pairs_hook=journal._pairs)
    check(type(obj) is dict, 'invalid_input')
    return obj


def digest(b):
    return hashlib.sha256(b).hexdigest()


def identity(row):
    check(type(row) is dict and TASK <= row.keys(), 'invalid_task')
    for k in ('project', 'task'):
        journal.identifier(row[k])
        journal._portable(row[k])
    journal.text(row['goal'])
    return row['project'], row['task']


def select(data, project, task):
    check(set(data) == {'schema', 'tasks'} and data['schema'] == 'acp-workflow-1',
          'invalid_export')
    tasks = data['tasks']
    check(type(tasks) is list and len(tasks) <= 100, 'invalid_tasks')
    options = {}
    for row in tasks:
        name = identity(row)
        check(set(row) - TASK - {'receipts'} in ({'steps'}, {'artifacts'}), 'invalid_task')
        receipts = row.get('receipts', {})
        check(type(receipts) is dict, 'invalid_receipts')
        for op, receipt in receipts.items():
            journal.identifier(op)
            journal.identifier(receipt)
        options[name] = row
    check(len({(p.lower(), t.lower()) for p,t in options}) == len(tasks), 'duplicate_task')
    check((project is None) == (task is None), 'incomplete_selector')
    if project is not None:
        check((project, task) in options, 'unknown_task')
        return options[project, task], None
    if len(tasks) != 1:
        return None, result('select_task', 'no_task' if not tasks else 'ambiguous_task',
                            choices=[dict(project=p, task=t) for p,t in sorted(options)])
    return tasks[0], None


def proposed(row):
    return graph.adapt(row['steps']) if 'steps' in row else graph.draft(row['artifacts'])


def approval(data, pin, task):
    check(type(pin) is str and digest(data) == pin, 'review_pin')
    doc = decode(data)
    check(set(doc) == REVIEW and doc['schema'] == 'acp-review-1', 'invalid_review')
    check(identity(doc) == identity(task), 'review_task')
    check(doc['goal'] == task['goal'], 'goal_changed')
    check(type(doc['generation']) is int and doc['generation'] > 0, 'review_generation')
    cards._check_digest(doc['anchor'])
    doc['requires'] = graph.validate(doc['requires'])
    return doc


def head(store, current, review):
    """Match the unmodified v0.3 journal and its original card, before reading any evidence."""
    folder = journal._directory(store, current)
    receipts = journal._receipt_dir(store, current)
    with journal._task_lock(folder, writing=False) as locked:
        state = journal._head(folder, receipts, current, review['generation'])
        n, old, latest = state
        check(old and latest, 'verified_state_required')
        if not locked:
            check(journal._head(folder, receipts, current, n) == state, 'state_changed')
    check(old['goal'] == review['goal'], 'goal_changed')
    ids = old['sources'].keys()
    check(ids == set(old['read']) == old['facts'].keys(), 'incomplete_facts')
    check(ids == review['requires'].keys(), 'unreviewed_sources')
    scope = {k: old[k] for k in journal.CURRENT}
    hashes = {k: f['sha256'] for k, f in old['facts'].items()}
    anchor = journal._digest(['reorient-1', latest, scope, list(scope['sources']), hashes])
    check(anchor == review['anchor'], 'anchor_mismatch')
    return old, anchor


def status(args, task, review, current, supplied):
    journal.validate(current)
    check(identity(current) == identity(review), 'current_task')
    check(current['goal'] == review['goal'], 'goal_changed')
    old, anchor = head(args.store, current, review)
    return _status_from_head(task, review, current, supplied, old, anchor)


def _status_from_head(task, review, current, supplied, old, anchor):
    # Internal only. Callers must verify the current scope and original journal first.
    check(set(current['read']) == old['sources'].keys() == current['sources'].keys(),
          'read_scope_changed')
    paths = set()
    for k,src in current['sources'].items():
        check(src['path'] == old['sources'][k]['path'], 'path_changed')
        paths.add(unicodedata.normalize('NFC',src['path']).casefold())
    check(len(paths) == len(current['sources']), 'path_alias')
    actions = {'pending':'verify_only', 'confirmed':'skip', 'not_executed':'new_authorization_required'}
    effects = {k:actions[e['status']] for k,e in sorted(old['effects'].items())}
    waiting = [k for k,v in effects.items() if v == 'verify_only']
    decision = ('verify_only' if waiting else 'review' if old['questions'] or
                'new_authorization_required' in effects.values() else
                'complete' if old['reason'] == 'complete' else 'recheck')
    expected = dict(schema='acp-card-1', project=old['project'], task=old['task'],
                    generation=review['generation'], anchor=anchor, decision=decision)
    expected['prompt'] = cards.draft_text(expected)
    check(type(supplied.get('generation')) is int and supplied == expected, 'card_mismatch')
    info = dict(project=old['project'], task=old['task'], generation=review['generation'], effects=effects)
    if waiting:
        return old, info, result('verify_only', 'check_receipts', waiting=waiting, **info)
    if decision == 'review':
        return old, info, result('review', 'open_questions_or_authorization', **info)
    # The export can flag inconsistent receipts, never promote a pending action.
    if any(old['effects'].get(k, {}).get('receipt') != value
           for k,value in task.get('receipts', {}).items()):
        return old, info, result('verify_only', 'receipt_disagreement', **info)
    return old, info, None


def closure(requires, target):
    if target is None:
        return set(requires)
    check(target in requires, 'unknown_fact')
    found, todo = set(), [target]
    while todo:
        k = todo.pop()
        if k not in found:
            todo.extend(requires[k])
            found.add(k)
    return found


def observe(root, scope, old, keys):
    bad = {}
    for k in sorted(keys):
        src = scope['sources'][k]
        if src['revision'] != old['sources'][k]['revision']:
            bad[k] = 'revision'
            continue
        try:
            p = journal._checked_base(root / src['path'])
            if not p.is_file() or p.stat().st_nlink != 1:
                raise ValueError('not_independent')
            if journal.fingerprint(root, src['path']) != old['facts'][k]['sha256']:
                bad[k] = 'content'
        except (ValueError, OSError):
            bad[k] = 'unavailable'
    return bad


def preview(args):
    export_bytes = raw(args.export)
    task, stop = select(decode(export_bytes), args.project, args.task)
    if stop:
        return stop
    proposal = proposed(task)
    if args.command == 'draft':
        holes = {k for k,v in proposal.items() if v is None}
        holes.update(i for inputs in proposal.values() for i in inputs or () if i not in proposal)
        return result('draft', 'independent_review_required', requires=proposal, unknown=sorted(holes),
                      project=task['project'], task=task['task'])
    review_bytes = raw(args.review)
    review = approval(review_bytes, args.pin, task)
    approved = review['requires']
    changes = graph.diff(approved, proposal)
    if args.command == 'compare':
        return result('review' if changes['impacted'] else 'match', 'structure_only',
                      delta=changes, affected=changes['impacted'])
    if args.expected is not None or args.anchor is not None:
        check((args.expected, args.anchor) == (review['generation'], review['anchor']), 'independent_pair')
    current_bytes = raw(args.current)
    current = decode(current_bytes)
    if not journal._checked_base(args.card).exists():
        # No card issuance during recovery. Check the independently approved head first.
        journal.validate(current)
        check(identity(current) == identity(review), 'current_task')
        check(current['goal'] == review['goal'], 'goal_changed')
        head(args.store, current, review)
        return result('blocked', 'missing_card_check_same_generation')
    card_bytes = raw(args.card, 4096)
    card = decode(card_bytes)
    old, info, stop = status(args, task, review, current, card)
    if stop:
        return stop
    selected = closure(approved, args.fact)
    dirty = set(changes['impacted'])
    checks = selected - dirty
    root = journal._checked_base(args.root)
    check(root.is_dir(), 'root')
    bad = {}
    for turn in range(2):
        if turn:
            check(raw(args.current) == current_bytes, 'grant_changed')
        seen = observe(root, current, old, checks)
        # A transient failure is sticky. Never replace an earlier bad observation.
        for k,v in seen.items():
            bad.setdefault(k, v)
        check(raw(args.current) == current_bytes and raw(args.review) == review_bytes and
              raw(args.export) == export_bytes and raw(args.card,4096) == card_bytes, 'input_changed')
        check(head(args.store, current, review)[0] == old, 'state_changed')
    dirty.update(graph.affected(approved, set(bad)))
    dirty.update(graph.affected(proposal, set(bad)))
    eligible = ({args.fact} if args.fact else selected) - dirty
    needs_review = args.fact in dirty if args.fact else bool(dirty)
    decision = 'review' if needs_review else 'ready'
    if not args.fact and not needs_review and old['reason'] == 'complete':
        decision = 'complete'
    # Only suggest direct causes in scope. A cause is a review item, not a rerun order.
    causes = set(bad)
    for label in ('unknown', 'changed', 'removed', 'added'):
        causes.update(changes[label])
    if args.fact:
        causes.intersection_update(selected)
    return result(decision, 'review_changes' if needs_review else 'verified_scope',
                  ready=sorted(eligible), affected=sorted(dirty), changed=bad,
                  checked=sorted(checks), review_causes=sorted(causes), delta=changes, scope='fact' if args.fact else 'task', **info)


class SafeParser(argparse.ArgumentParser):
    def error(self, message):
        raise Pause('invalid_arguments')


def parse(argv):
    flags = [w.split('=',1)[0] for w in argv if w.startswith('--')]
    check(len(flags)==len(set(flags)), 'duplicate_argument')
    parser = SafeParser(description=__doc__, allow_abbrev=False)
    subs = parser.add_subparsers(dest='command', required=True)
    for command in ['draft','compare','preview']:
        p = subs.add_parser(command, allow_abbrev=False)
        p.add_argument('--export', type=Path)
        p.add_argument('--project')
        p.add_argument('--task')
        if command != 'draft':
            p.add_argument('--review', type=Path)
            p.add_argument('--pin', required=True)
        if command == 'preview':
            p.add_argument('--bundle', type=Path, help='Explicitly approved local bundle with fixed names')
            for key in ('root','store','current','card'):
                p.add_argument('--'+key, type=Path)
            p.add_argument('--fact')
            p.add_argument('--expected', type=int)
            p.add_argument('--anchor')
    a = parser.parse_args(argv)
    files = dict(export='export.json')
    if a.command != 'draft':
        files['review'] = 'review.json'
    if a.command == 'preview':
        files.update(root='files', store='state', current='current.json', card='card.json')
    if getattr(a,'bundle',None):
        check(not any(getattr(a,k) for k in files), 'mixed_layout')
        for k,v in files.items():
            setattr(a,k,a.bundle/v)
    check(all(getattr(a,k) for k in files), 'missing_input')
    return a


def main(argv):
    try:
        out = preview(parse(argv))
    except Pause as exc:
        out = result('blocked', exc.reason)
    except journal.StateConflict:
        out = result('blocked','check_state')
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        out = result('blocked','invalid_or_unavailable')
    print(json.dumps(out, ensure_ascii=True, sort_keys=True, separators=(',',':')))
    return 0 if out['decision'] in ('draft','match','ready','complete') else 3


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
