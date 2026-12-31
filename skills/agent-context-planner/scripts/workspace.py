"""Read-only M4 workspace preview for explicitly selected static exports."""
import hashlib
import json
import os
from pathlib import Path
import stat
import sys
import unicodedata

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuity as journal
import workflow as wf
import handoff
import partition_graph as graph

check = wf.check
MAX_BYTES = 8 * 1024 * 1024
COMMON = {'schema', 'project', 'task', 'goal', 'sources'}
FORMATS = {'review': 'acp-catalog-1', 'export': 'acp-inventory-1', 'permit': 'acp-access-1'}


def result(decision, reason, **info):
    return dict(decision=decision, reason=reason, writes=0, execute=False, **info)


def portable(path):
    for part in journal._relative_parts(path):
        check(not set(part).intersection('<>"|?*'), 'unsafe_path')
    return unicodedata.normalize('NFC', path).casefold()


def merge_workflow(workflow_bytes, current_shards):
    """Translate M0 project steps or artifact records and metadata; never copy read permissions.

    Each supplied metadata shard uses a v0.3 current shape for the same logical task.
    Multiple shards may provide disjoint IDs. No paths are followed by this adapter.
    """
    rows, first = {}, None
    for raw in current_shards:
        current = wf.decode(raw)
        journal.validate(current)
        if first is None:
            first = {k:current[k] for k in wf.TASK}
        check(all(first[k] == current[k] for k in wf.TASK), 'wrong_task')
        check(not rows.keys() & current['sources'].keys(), 'duplicate_source')
        rows.update(current['sources'])
        check(len(rows) <= graph.MAX_IDS, 'source_limit')
    check(first and rows, 'empty_inventory')
    task, _ = wf.select(wf.decode(workflow_bytes),first['project'],first['task'])
    check(task['goal'] == first['goal'], 'goal_changed')
    steps = 'steps' in task
    records = task['steps' if steps else 'artifacts']
    output, inputs = ('produces','inputs') if steps else ('output','used')
    check(type(records) is list and 0 < len(records) <= graph.MAX_IDS, 'invalid_steps')
    for step in records:
        check(type(step) is dict and {output} <= step.keys() <= {output,inputs}, 'invalid_step')
        keys = step[output] if steps else [step[output]]
        check(type(keys) is list and 0 < len(keys) <= graph.MAX_IDS, 'invalid_outputs')
        for k in keys:
            check(k in rows and 'requires' not in rows[k], 'unknown_or_duplicate_output')
            rows[k]['requires'] = step.get(inputs)
    proposed = dict(schema=FORMATS['export'],sources=rows,**first)
    data = json.dumps(proposed,ensure_ascii=False,sort_keys=True).encode()
    check(len(data)<=MAX_BYTES,'input_size')
    catalog(data,prior=False)
    return data


def catalog(raw, *, prior):
    doc = wf.decode(raw)
    expected = COMMON | ({'parts'} if prior else set())
    check(set(doc) == expected and doc['schema'] == FORMATS['review' if prior else 'export'],
          'catalog_schema')
    wf.identity(doc)
    rows = doc['sources']
    check(type(rows) is dict and 0 < len(rows) <= graph.MAX_IDS, 'source_limit')
    paths, edges, parts = set(), {}, {}
    for key, row in rows.items():
        required = {'path','revision'} | ({'part','requires'} if prior else set())
        check(type(row) is dict and required <= row.keys() <= required | {'requires'}, 'source_schema')
        journal.identifier(row['revision'])
        path = portable(row['path'])
        check(path not in paths, 'path_alias')
        paths.add(path)
        deps = row.get('requires')
        if deps is None and not prior:
            edges[key] = []
        else:
            edges[key] = deps
        if prior:
            graph.check_part(row['part'])
            parts.setdefault(row['part'], set()).add(key)
    graph.validate(edges, live=not prior)
    if prior:
        check(type(doc['parts']) is dict and parts.keys() == doc['parts'].keys(), 'partition_set')
        for part, head in doc['parts'].items():
            check(len(parts[part]) <= graph.PART_SIZE, 'partition_size')
            check(type(head) is dict and set(head) == {'generation','anchor'} and
                  type(head['generation']) is int and head['generation'] > 0, 'partition_head')
            wf.cards._check_digest(head['anchor'])
    return doc, edges, parts


def compatible(old, live):
    check(wf.identity(old) == wf.identity(live), 'wrong_task')
    check(old['goal'] == live['goal'], 'goal_changed')
    graph.check_ids(old['sources'].keys() | live['sources'].keys(), combined=True)


def draft(home, prior_pin=None):
    """Pure proposal. No file discovery, fingerprinting, authorization or state writes."""
    raw = wf.raw(home/'export.json', MAX_BYTES)
    live, edges, _ = catalog(raw, prior=False)
    prior = {}
    delta = None
    if prior_pin is not None:
        review = wf.raw(home/'review.json', MAX_BYTES)
        check(wf.digest(review) == prior_pin, 'review_pin')
        old, _, _ = catalog(review, prior=True)
        compatible(old, live)
        prior = {k:v['part'] for k,v in old['sources'].items()}
        original, actual = old['sources'], live['sources']
        common = original.keys() & actual.keys()
        delta = dict(added=len(actual.keys()-original.keys()), removed=len(original.keys()-actual.keys()),
                     path_changes=sum(original[k]['path']!=actual[k]['path'] for k in common),
                     revision_changes=sum(original[k]['revision']!=actual[k]['revision'] for k in common),
                     dependency_changes=sum(actual[k].get('requires') is None or
                         set(actual[k]['requires'])!=set(original[k]['requires']) for k in common))
    proposed = graph.assign(live['sources'], prior)
    missing = set().union(*edges.values()) - edges.keys()
    unknown = {k for k,v in live['sources'].items() if v.get('requires') is None}
    check(wf.raw(home/'export.json', MAX_BYTES) == raw, 'input_changed')
    if prior_pin is not None:
        check(wf.raw(home/'review.json', MAX_BYTES) == review, 'input_changed')
    return result('draft','independent_review_required', assignments=proposed,
                  partitions=len(set(proposed.values())), unknown=sorted(missing | unknown),
                  unchanged_assignments=len(prior.keys() & proposed.keys()), delta=delta)


def partition_inputs(export_bytes, proposal):
    """Return unapproved per-partition v0.3 current drafts. No directory or journal I/O."""
    live, edges, _ = catalog(export_bytes, prior=False)
    rows = live['sources']
    check(set(rows) == set(proposal) and all(row.get('requires') is not None
          for row in rows.values()), 'incomplete_draft')
    graph.validate(edges)
    groups = {}
    for k in sorted(rows):
        part = proposal[k]
        graph.check_part(part)
        items = groups.setdefault(part, {})
        items[k] = {field:rows[k][field] for field in ('path','revision')}
        check(len(items) <= graph.PART_SIZE, 'partition_size')
    return {part:dict(project=live['project'], task=part, goal=live['goal'],
                      sources=items, read=[]) for part,items in groups.items()}


def stamp(st):
    return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns,
            getattr(st, 'st_birthtime_ns', None))


def single_file(st):
    return (stat.S_ISREG(st.st_mode) and st.st_nlink == 1 and
            not (getattr(st, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT))


def same_open_file(path_stat, handle_stat):
    if not single_file(handle_stat):
        return False
    if os.name != 'nt':
        return stamp(path_stat) == stamp(handle_stat)
    # Windows path stat can report creation time as ctime while fstat reports
    # change time. Compare both clocks within their own interface on each pass.
    birth = getattr(path_stat, 'st_birthtime_ns', None)
    return (path_stat.st_ino != 0 and os.path.samestat(path_stat, handle_stat)
            and birth is not None and birth == getattr(handle_stat, 'st_birthtime_ns', None)
            and path_stat.st_size == handle_stat.st_size
            and path_stat.st_mtime_ns == handle_stat.st_mtime_ns)


def exact_entry(folder, name, cache):
    # Directory metadata requires a separate grant. Cache only within this pass.
    attrs = os.fstat(folder) if type(folder) is int else folder.stat()
    identity = attrs.st_dev, attrs.st_ino
    if identity not in cache:
        names = {}
        for n in os.listdir(folder):
            names.setdefault(unicodedata.normalize('NFC', n).casefold(), []).append(n)
        cache[identity] = stamp(attrs), names
    before, names = cache[identity]
    check(stamp(attrs) == before, 'directory_changed')
    wanted = unicodedata.normalize('NFC', name)
    hits = names.get(wanted.casefold(), [])
    check(len(hits) == 1 and unicodedata.normalize('NFC', hits[0]) == wanted, 'alias_or_missing')
    return hits[0]


def fingerprint(root, rel, cache):
    """Hash a single approved file. Pin path components to open directory handles on POSIX."""
    parts = journal._relative_parts(rel)
    root = journal._checked_base(root)
    handles = []
    try:
        if os.name == 'posix':
            flags = os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY
            handles.append(os.open(root, flags))
            for name in parts[:-1]:
                fd = handles[-1]
                handles.append(os.open(exact_entry(fd, name, cache), flags, dir_fd=fd))
            fd = handles[-1]
            name = exact_entry(fd, parts[-1], cache)
            before = os.stat(name, dir_fd=fd, follow_symlinks=False)
            check(single_file(before), 'unsafe_source')
            file = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            stream = os.fdopen(file, 'rb')
        else:
            target = root
            for part in parts:
                target = journal._no_link(target / exact_entry(target, part, cache))
            before = target.stat()
            check(single_file(before), 'unsafe_source')
            stream = target.open('rb')
        with stream:
            opened = os.fstat(stream.fileno())
            check(same_open_file(before, opened), 'source_changed')
            digest = hashlib.file_digest(stream, 'sha256').hexdigest()
            after = os.fstat(stream.fileno())
            check(single_file(after) and stamp(opened) == stamp(after), 'source_changed')
        final = journal._checked_base(root / rel).stat()
        check(single_file(final) and stamp(final) == stamp(before), 'source_changed')
        return digest, (stamp(before), stamp(opened))
    finally:
        for fd in reversed(handles):
            os.close(fd)


class Workspace:
    def __init__(self, home, pin, epoch=None):
        self.home = journal._checked_base(home)
        self.raw = {}
        self.stamps = {}
        permit = self.document('permit', pin)
        check(set(permit) == {'schema','epoch','review_sha256','export_sha256','read','withdrawn','moves','history'}
              and permit['schema'] == FORMATS['permit'], 'permit_schema')
        self.epoch = permit['epoch']
        check(type(self.epoch) is int and self.epoch > 0 and
              (epoch is None or (type(epoch) is int and self.epoch == epoch)), 'epoch_mismatch')
        self.document('review', permit['review_sha256'])
        self.document('export', permit['export_sha256'])
        self.old, self.edges, self.members = catalog(self.raw['review'], prior=True)
        self.live, self.now, _ = catalog(self.raw['export'], prior=False)
        compatible(self.old, self.live)
        old = self.old['sources']
        new = self.live['sources']
        check(type(permit['read']) is list and type(permit['withdrawn']) is list and
              type(permit['moves']) is dict, 'permit_schema')
        graph.check_ids(permit['read'])
        graph.check_ids(permit['withdrawn'])
        check(type(permit['history']) is list, 'history_grant')
        graph.check_ids(permit['history'])
        self.history = set(permit['history'])
        check(self.history <= self.members.keys(), 'history_grant')
        self.read = set(permit['read'])
        withdrawn = set(permit['withdrawn'])
        moves = permit['moves']
        check(self.read <= old.keys() and withdrawn <= old.keys() and
              not self.read & withdrawn and moves.keys() <= self.read, 'grant_conflict')
        for k, target in moves.items():
            check(k in new and new[k]['path'] == target and old[k]['path'] != target, 'move_mismatch')
            portable(target)
        # A move may never reassign a previously reviewed path to another logical ID.
        owners = {portable(v['path']):k for k,v in old.items()}
        for k,item in new.items():
            check(owners.get(portable(item['path']), k) == k, 'path_reassigned')
        self.changed = set(old.keys() ^ new.keys())
        self.denied = old.keys() - self.read
        self.withdrawn = withdrawn
        self.moved = set(moves)
        self.unknown = set().union(*self.now.values()) - new.keys()
        graph.check_ids(old.keys() | new.keys() | self.unknown, combined=True)
        for k in old.keys() & new.keys():
            before, after = old[k], new[k]
            if after.get('requires') is None:
                self.unknown.add(k)
            if (before['revision'] != after['revision'] or
                    moves.get(k, before['path']) != after['path'] or
                    set(self.edges[k]) != set(self.now[k])):
                self.changed.add(k)
        self.recheck()

    def document(self, key, digest):
        path = self.home/(key+'.json')
        raw = wf.raw(path, MAX_BYTES)
        check(wf.digest(raw) == digest, key+'_pin')
        self.raw[key] = raw
        self.stamps[key] = stamp(path.stat())
        return wf.decode(raw)

    def recheck(self, *, full=True):
        for key, raw in self.raw.items():
            path = journal._checked_base(self.home/(key+'.json'))
            current = path.stat()
            check(stamp(current) == self.stamps[key] and current.st_nlink == 1, 'input_changed')
            if full:
                check(wf.raw(path, MAX_BYTES) == raw, 'input_changed')

    def heads(self, parts):
        """Bind the selected partitions to v0.3-format, independently pinned journals."""
        facts = {}
        check(parts <= self.history, 'history_grant')
        for part in sorted(parts):
            self.recheck(full=False)
            head = self.old['parts'][part]
            ident = dict(project=self.old['project'], task=part)
            store = journal._state_dir(self.home/'state', self.old['task'])
            _, snapshot, tail = handoff.read_head(store, ident, head['generation'])
            check(handoff.original_anchor(snapshot, tail) == head['anchor'], 'partition_anchor')
            check(snapshot['goal'] == self.old['goal'] and
                  snapshot['sources'].keys() == self.members[part], 'partition_scope')
            # These journals hold evidence only. Act on operations through the primary workflow.
            check(not snapshot['effects'] and not snapshot['questions'] and
                  snapshot['reason'] in ('milestone','complete','handoff','quota'), 'review_primary_task')
            for k, src in snapshot['sources'].items():
                approved = self.old['sources'][k]
                check(all(src[f] == approved[f] for f in ('path','revision')), 'partition_binding')
                facts[k] = snapshot['facts'][k]['sha256']
        return facts

    def resume(self, key=None):
        selected = graph.closure(self.edges, key)
        seeds = self.denied | self.unknown | self.changed
        impact = graph.affected(self.edges, self.now, seeds)
        scope = dict(scope='fact' if key else 'workspace', epoch=self.epoch,
                     sources=len(self.edges), selected=len(selected), partitions=len(self.members))
        def pause(reason, dirty, count=0, n=0):
            return result('review', reason, **scope, affected=len(selected & dirty) if key else len(dirty),
                          checked=count, partitions_checked=n, next_check='review_scope')
        if (selected & impact) or (key is None and impact):
            if selected & graph.affected(self.edges, self.now, self.withdrawn):
                return pause('withdrawn', impact)
            if selected & graph.affected(self.edges, self.now, self.denied):
                return pause('check_access', impact)
            return pause('review_inventory', impact)
        parts = {self.old['sources'][k]['part'] for k in selected}
        if not parts <= self.history:
            return pause('check_history_access', selected)
        expected = self.heads(parts)
        self.recheck()
        first, bad = {}, set()
        for turn in range(2):
            cache = {}
            for k in sorted(selected):
                self.recheck(full=False)
                check(k in self.read and k not in self.withdrawn, 'check_access')
                try:
                    value = fingerprint(self.home/'files', self.live['sources'][k]['path'], cache)
                except (wf.Pause, ValueError, OSError):
                    bad.add(k)
                    continue
                if value[0] != expected[k] or (turn and first.get(k) != value):
                    bad.add(k)
                if not turn:
                    first[k] = value
            self.recheck()
        check(expected == self.heads(parts), 'partition_changed')
        self.recheck()
        # Re-stat previous evidence after the last journal pass. Never use a
        # metadata match to skip the two content reads above.
        for k, (_, (original, _)) in first.items():
            self.recheck(full=False)
            try:
                p = journal._checked_base(self.home/'files'/self.live['sources'][k]['path'])
                attrs = p.stat()
                if not single_file(attrs) or stamp(attrs) != original:
                    bad.add(k)
            except (ValueError, OSError):
                bad.add(k)
        self.recheck()
        if bad:
            return pause('refresh_sources', graph.affected(self.edges,self.now,bad),len(selected),len(parts))
        return result('ready','verified_evidence_only', **scope, affected=0,
                      checked=len(selected), partitions_checked=len(parts),
                      moved=len(selected & self.moved), next_check='verify_primary_task')


def main(argv):
    try:
        p = wf.SafeParser(description=__doc__, allow_abbrev=False)
        commands = p.add_subparsers(dest='command', required=True)
        for cmd in ('draft','resume'):
            parser = commands.add_parser(cmd, allow_abbrev=False)
            parser.add_argument('--bundle', type=Path, default=Path.cwd())
            if cmd == 'draft':
                parser.add_argument('--prior-pin')
                parser.add_argument('--assignments', action='store_true')
            else:
                parser.add_argument('--pin', required=True)
                parser.add_argument('--epoch', type=int)
                parser.add_argument('--fact')
        flags = [v.split('=',1)[0] for v in argv if v.startswith('--')]
        check(len(flags) == len(set(flags)), 'duplicate_argument')
        a = p.parse_args(argv)
        home = journal._checked_base(a.bundle)
        if a.command == 'draft':
            out = draft(home, a.prior_pin)
            out['sources'] = len(out['assignments'])
            if not a.assignments:
                del out['assignments']
                out['unknown_count'] = len(out.pop('unknown'))
        else:
            out = Workspace(home, a.pin, a.epoch).resume(a.fact)
    except wf.Pause as exc:
        out = result('blocked', exc.reason)
    except journal.StateConflict:
        out = result('blocked', 'verify_partition_history')
    except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
        out = result('blocked','invalid_or_unavailable')
    payload = (json.dumps(out, ensure_ascii=True, sort_keys=True, separators=(',',':'))+'\n').encode()
    sys.stdout.buffer.write(payload)
    return 0 if out['decision'] in ('ready','draft') else 3


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
