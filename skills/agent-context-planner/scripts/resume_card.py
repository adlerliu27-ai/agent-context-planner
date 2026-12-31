"""Explicit local checkpoint and compaction recovery. Only 'save' writes to the local store."""
import argparse
import json
import re
from pathlib import Path
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuity as journal
from reorient import LIMIT, compact, draft_text, project


def require(ok, code):
    if not ok:
        raise journal.StateConflict(code)


def exact(path, current):
    fresh = journal.read_doc(journal._checked_base(path))
    require(fresh == current and list(fresh['sources']) == list(current['sources']), 'current_changed')


def inspect_save(store, root, current, packet, expected, backfill=None):
    """Compare a complete caller-reviewed snapshot, never infer a successful external action."""
    journal.need(isinstance(packet, dict) and set(packet) == journal.EXTRA, 'packet')
    new = {**current, **packet}
    journal.validate(new, saved=True)
    folder = journal._directory(store, current)
    receipts = journal._receipt_dir(store, current)
    with journal._task_lock(folder, writing=False):
        n, old, previous = journal._head(folder, receipts, current, expected or None)
        require(n == expected, 'generation_mismatch')
        require(not n or previous, 'verified_generation_required')
        action, waiting = journal.effect_transition(new, old, backfill)
        # Card anchors cover the full, freshly authorised scope. Denied sources
        # are never opened. A plain checkpoint remains available independently.
        if new['sources'].keys() - set(new['read']):
            return 'review_current', waiting, 'outside_read_scope'
        for key in new['read']:
            try:
                digest = journal.fingerprint(root, new['sources'][key]['path'])
            except (OSError, ValueError):
                return 'review_current', waiting, 'source_unavailable'
            if key in new['facts']:
                journal.need(new['facts'][key]['sha256'] == digest, 'evidence changed')
        # A pause alone is not new work. Preserve completion and explicit action transitions.
        keyset = (journal.CURRENT | journal.EXTRA) - {'reason'}
        same = bool(old and all(new[k] == old[k] for k in keyset)
                    and list(new['sources']) == list(old['sources']))
        if same and (old['reason'] == new['reason'] or new['reason'] in ('quota','handoff','milestone')):
            action = 'reuse'
        return action, waiting, None


def view(args, current, n, *, after=False, source_hashes=None):
    plan = journal.resume(args.store, args.root, current, expected=n, include_scope=True, with_anchor=True,
                          source_hashes=source_hashes)
    if after:
        require(plan['anchor'] == args.anchor, 'anchor_mismatch')
    exact(args.current, current)
    # Never mint a fresh card over stale evidence or a changed permission list.
    # Unresolved effects, questions and outstanding reads can still be handed off as such.
    require(not any(plan[k] for k in ('goal_changed','changed','blocked','scope_reduced')), 'review_current')
    projection = project(current, plan, goal=args.goal)
    card = dict(schema='acp-card-1', project=current['project'], task=current['task'], generation=n,
                anchor=plan['anchor'], decision=projection['decision'])
    card['prompt'] = draft_text(card)
    if after:
        raw = journal._checked_base(args.card)
        journal.need(raw.is_file() and raw.stat().st_size <= 4096, 'card')
        supplied = journal.read_doc(raw)
        require(isinstance(supplied, dict) and type(supplied.get('generation')) is int
                and supplied == card, 'card_mismatch')
        # Recompute from the verified plan, never trust a prompt or decision from a document.
        if args.fact is not None and card['decision'] in ('verify_only', 'review'):
            # Scope, independent anchor and card must already match before emitting IDs.
            info = {'decision': card['decision']}
            waiting = sorted(k for k,v in plan['effects'].items() if v=='verify_only')
            if waiting:
                info.update(first_unverified=waiting[0], unverified_count=len(waiting))
            raise journal.StateConflict('fact_unavailable', **info)
        out = compact(project(current, plan, args.fact, args.goal))
        out['anchor'] = plan['anchor']
        return out
    return card


def _check_digest(value):
    require(type(value) is str and re.fullmatch("[a-f0-9]{64}", value), 'digest')


def _source_pins(entries):
    """Only plain, immutable pins. Never accept code or locators from evidence."""
    require(type(entries) is dict and entries, 'dependencies')
    pins = {}
    for name, pair in entries.items():
        require(type(name) is str, 'id')
        journal.identifier(name)
        require(type(pair) is tuple and len(pair) == 2 and type(pair[0]) is str, 'version')
        journal.text(pair[0])
        _check_digest(pair[1])
        pins[name] = pair
    return pins


def _bind(scope, bindings, fact):
    """Freeze the host's independent expectations before calling its reader."""
    require(type(bindings) is dict and all(type(k) is str for k in bindings), 'bindings')
    require(type(fact) is str and fact in bindings and
            bindings.keys() == scope['sources'].keys() == set(scope['read']), 'read_scope')
    hashes, pins = {}, {}
    for name, row in bindings.items():
        require(type(row) is dict and set(row) == {'path', 'sha256', 'dependencies'}, 'binding')
        require(type(row['path']) is str and row['path'] == scope['sources'][name]['path'], 'path')
        _check_digest(row['sha256'])
        hashes[name] = row['sha256']
        for dep, pin in _source_pins(row['dependencies']).items():
            require(pins.setdefault(dep, pin) == pin, 'inconsistent_binding')
    return hashes, pins


def resume_checked(*, root, store, current, card, expected, anchor, goal, fact,
                   bindings, read_sources):
    """Read one fact with an explicit trusted local resolver. No implicit fallback.

    The caller supplies authorized source pins saved separately from the card.
    read_sources(sorted_ids) must read fresh versions, enforce access and acceptance,
    and return a dict of (version, sha256) tuples. Failures yield metadata only.
    This is a two-pass observation, not a transaction across independent stores.
    """
    stage = 'scope'
    try:
        require(type(expected) is int and expected > 0 and callable(read_sources), 'inputs')
        _check_digest(anchor)
        args = argparse.Namespace(root=Path(root).absolute(), store=Path(store).absolute(),
                                  current=Path(current).absolute(), card=Path(card).absolute(),
                                  goal=goal, anchor=anchor, fact=fact)
        scope = journal.read_doc(journal._checked_base(args.current))
        journal.validate(scope)
        require(type(goal) is str and scope['goal'] == goal, 'goal')
        hashes, pins = _bind(scope, bindings, fact)
        ids = tuple(sorted(pins))

        def checked_view():
            exact(args.current, scope)
            return view(args, scope, expected, after=True, source_hashes=hashes)

        stage = 'before'
        require(_source_pins(read_sources(ids)) == pins, 'unavailable')
        stage = 'planner'
        result = checked_view()
        require(len(json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode()) < LIMIT,
                'full_resume_required')
        stage = 'after'
        require(_source_pins(read_sources(ids)) == pins, 'unavailable')
        # Detect local changes during the second source read, too.
        require(checked_view() == result, 'concurrent_update')
        return result
    except Exception:
        # Never expose a previously selected note, path or resolver exception.
        return {'status': 'blocked', 'stage': stage}


def _graph(bindings, requires):
    """Validate a complete acyclic declaration. No implicit empty adjacency lists."""
    require(type(requires) is dict and type(bindings) is dict and
            0 < len(bindings) <= 100 and bindings.keys() == requires.keys(), 'graph')
    graph = {}
    for name, edges in requires.items():
        journal.identifier(name)
        require(type(edges) in (list, tuple) and len(edges) <= len(bindings)
                and all(type(x) is str and x in bindings for x in edges)
                and len(set(edges)) == len(edges), 'graph')
        graph[name] = tuple(sorted(edges))
    closures = {}

    def visit(key, path):
        require(key not in path, 'cycle')
        if key not in closures:
            nodes = {key}
            for dep in graph[key]:
                nodes.update(visit(dep, path | {key}))
            closures[key] = frozenset(nodes)
        return closures[key]

    for name in graph:
        visit(name, set())
    return graph, closures


def scope_pin(*, anchor, bindings, requires):
    """At initial review, pin the host's full dependency declaration outside the task."""
    _check_digest(anchor)
    graph, _ = _graph(bindings, requires)
    for row in bindings.values():
        require(type(row) is dict and set(row) == {'path', 'sha256', 'dependencies'}, 'binding')
        journal._relative_parts(row['path'])
        _check_digest(row['sha256'])
        _source_pins(row['dependencies'])
    return journal._digest(['acp-dependencies-1', anchor, bindings, graph])


def _scoped_metadata(args, scope, hashes):
    """Rebuild the issuance anchor from *historical* digests. No live fact reads here."""
    exact(args.current, scope)
    folder = journal._directory(args.store, scope)
    receipts = journal._receipt_dir(args.store, scope)
    with journal._task_lock(folder, writing=False) as locked:
        n, old, latest = journal._head(folder, receipts, scope, args.expected)
        require(latest and old, 'state')
        require(all(old[k] == scope[k] for k in journal.CURRENT), 'scope_changed')
        require(old['facts'].keys() == hashes.keys() and
                all(old['facts'][k]['sha256'] == h for k, h in hashes.items()), 'incomplete')
        original = journal._digest(['reorient-1', latest, scope, list(scope['sources']), hashes])
        require(original == args.anchor, 'anchor_mismatch')
        require(not old['questions'], 'questions')
        require(all(x['status'] == 'confirmed' for x in old['effects'].values()), 'effects')
        decision = 'complete' if old['reason'] == 'complete' else 'recheck'
        card = dict(schema='acp-card-1', project=scope['project'], task=scope['task'],
                    generation=n, anchor=original, decision=decision)
        card['prompt'] = draft_text(card)
        path = journal._checked_base(args.card)
        require(path.is_file() and path.stat().st_size <= 4096, 'card_mismatch')
        saved = journal.read_doc(path)
        require(type(saved) is dict and type(saved.get('generation')) is int and saved == card,
                'card_mismatch')
        if not locked:
            require(journal._head(folder, receipts, scope, args.expected) == (n, old, latest),
                    'concurrent_update')
        return dict(status='verified', generation=n, decision='fact_only',
                    effects={k: 'skip' for k in old['effects']},
                    selected=dict(id=args.fact, **old['facts'][args.fact]))


def resume_scoped(*, root, store, current, card, expected, anchor, goal, fact,
                  bindings, requires, dependency_pin, read_sources):
    """Verify one independently scoped fact. This never certifies the entire task.

    Pin a complete dependency graph at initial review. Supply trusted live permissions
    and the original bindings on resume. Prefer resume_checked for unknown dependencies.
    """
    stage, reason = 'scope', 'check_scope'
    try:
        require(type(expected) is int and expected > 0 and callable(read_sources), 'inputs')
        args = argparse.Namespace(root=Path(root).absolute(), store=Path(store).absolute(),
                                  current=Path(current).absolute(), card=Path(card).absolute(),
                                  goal=goal, anchor=anchor, fact=fact, expected=expected)
        scope = journal.read_doc(journal._checked_base(args.current))
        journal.validate(scope)
        require(type(goal) is str and scope['goal'] == goal, 'goal')
        _check_digest(dependency_pin)
        require(scope_pin(anchor=anchor, bindings=bindings, requires=requires) == dependency_pin,
                'dependency_binding')
        hashes, _ = _bind(scope, bindings, fact)
        _, closures = _graph(bindings, requires)
        selected = sorted(closures[fact])
        pins = {}
        for k in selected:
            pins.update(_source_pins(bindings[k]['dependencies']))
        ids = tuple(sorted(pins))
        stage, reason = 'planner', 'check_state'
        result = _scoped_metadata(args, scope, hashes)
        result.update(checked=len(selected), excluded=len(hashes) - len(selected))
        require(len(json.dumps(result, ensure_ascii=False, separators=(',', ':')).encode()) < LIMIT,
                'full_resume_required')
        for stage in ('before', 'after'):
            reason = 'check_source'
            try:
                live = read_sources(ids)
            except PermissionError:
                return dict(status='blocked', stage=stage, reason='check_access')
            except Exception:
                return dict(status='blocked', stage=stage, reason=reason)
            if live is None:
                return dict(status='blocked', stage=stage, reason='check_source')
            observed = _source_pins(live)
            require(observed.keys() == pins.keys(), 'incomplete_sources')
            reason = 'refresh_evidence'
            require(observed == pins, 'changed')
            reason = 'check_scope'
            exact(args.current, scope)
            reason = 'refresh_evidence'
            for k in selected:
                require(journal.fingerprint(args.root, scope['sources'][k]['path']) == hashes[k],
                        'changed')
            reason = 'check_state'
            refreshed = _scoped_metadata(args, scope, hashes)
            require(all(result[k] == v for k, v in refreshed.items()), 'concurrent_update')
        return result
    except journal.StateConflict as error:
        reason = {'effects': 'check_receipts', 'questions': 'review', 'incomplete': 'full_review',
                  'full_resume_required': 'full_review', 'current_changed': 'check_scope',
                  'scope_changed': 'check_scope'}.get(error.report['status'], reason)
    except PermissionError:
        reason = 'check_access'
    except Exception:
        pass
    return dict(status='blocked', stage=stage, reason=reason)


def parse():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    p.add_argument('action', choices=('plan','save','issue','resume'))
    for field in ('root','store','current'):
        p.add_argument('--'+field, type=Path, required=True)
    p.add_argument('--expected', type=int, required=True, help='Independently confirmed generation. 0 for first save.')
    goal = p.add_mutually_exclusive_group(required=True)
    goal.add_argument('--goal')
    goal.add_argument('--goal-stdin', action='store_true')
    p.add_argument('--input', type=Path, help='Reviewed v0.2.0 checkpoint packet')
    p.add_argument('--backfill', action='append', metavar='ID',
                   help='One explicitly verified historical receipt, plan/save only.')
    p.add_argument('--card', type=Path, help='Previously saved card. Supplies no authority.')
    p.add_argument('--anchor', help='Independent value recorded outside the card and store')
    p.add_argument('--fact')
    a = p.parse_args()
    saving = a.action in ('plan','save')
    checking = a.action == 'resume'
    if a.backfill and (not saving or len(a.backfill) != 1):
        p.error('Use --backfill once with plan/save')
    a.backfill = a.backfill[0] if a.backfill else None
    if a.expected < (0 if saving else 1) or saving != (a.input is not None):
        p.error('plan/save need --input and a base generation, issue/resume need a positive generation')
    if checking != (a.card is not None) or checking != (a.anchor is not None) or (a.fact is not None and not checking):
        p.error('resume requires --card and --anchor. Only resume can select a fact.')
    return a


def emit(obj):
    data = (json.dumps(obj, ensure_ascii=False, separators=(',', ':'))+'\n').encode()
    require(len(data) <= LIMIT, 'full_resume_required')
    sys.stdout.buffer.write(data)
    sys.stdout.buffer.flush()


def main():
    a = parse()
    saved = None
    try:
        if a.goal_stdin:
            raw = sys.stdin.buffer.read(2049)
            journal.need(len(raw) <= 2048, 'goal')
            a.goal = raw.decode('utf-8').removesuffix('\n').removesuffix('\r')
        current = journal.read_doc(journal._checked_base(a.current))
        journal.validate(current)
        require(a.goal == current['goal'], 'current_goal_mismatch')
        n = a.expected
        if a.input is not None:
            packet = journal.read_doc(journal._checked_base(a.input))
            choice, waiting, block = inspect_save(a.store, a.root, current, packet, n, a.backfill)
            exact(a.current, current)
            if a.action == 'plan':
                report = dict(base=n, recommendation=choice, pending_after=waiting, writes=0)
                if block:
                    report.update(card='blocked', cause=block)
                emit(report)
                return 0
            if block:
                raise journal.StateConflict('card_unavailable', cause=block, writes=0)
            if choice != 'reuse':
                n = saved = journal.checkpoint(a.store, a.root, current, packet, n,
                                               expected=n or None, backfill=a.backfill)
        emit(view(a, current, n, after=a.action=='resume'))
        return 0
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError) as error:
        if saved is not None:
            report = dict(status='saved_card_unavailable', generation=saved, recovery_allowed=False)
        elif isinstance(error, journal.StateConflict):
            report = error.report
        else:
            print('{"status":"invalid_input","recovery_allowed":false}', file=sys.stderr)
            return 2
        print(json.dumps(report), file=sys.stderr)
        return 3


if __name__ == '__main__':
    sys.exit(main())
