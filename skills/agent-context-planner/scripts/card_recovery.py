"""Reissue one independently pinned v0.3 card. No checkpoint or effect transitions."""
import json
import os
from pathlib import Path
import secrets
from types import SimpleNamespace

import continuity as journal
import resume_card as cards


def _read(path, limit):
    path = journal._checked_base(path)
    journal.need(path.is_file() and path.stat().st_nlink == 1, 'file')
    with path.open('rb') as handle:
        raw = handle.read(limit + 1)
    journal.need(len(raw) <= limit, 'size')
    return raw


def _present(path, issued):
    try:
        journal._checked_base(path).lstat()
    except FileNotFoundError:
        return False
    saved = json.loads(_read(path, 4096).decode('utf-8'), object_pairs_hook=journal._pairs)
    journal.need(type(saved) is dict and type(saved.get('generation')) is int and saved == issued,
                 'occupied')
    return True


def _target(args):
    card = journal._checked_base(args.card)
    journal._portable(card.name)
    journal.need(card.name not in ('', '..') and ':' not in card.name and
                 '..' not in card.parts and card.parent.is_dir(), 'output')
    for base in (args.store, args.root):
        folder = journal._checked_base(base)
        journal.need(folder.is_dir() and not journal._contains(folder, card), 'layout')
    return card.parent.stat()


def _head(args, scope, raw):
    journal.need(_read(args.current, 1 << 20) == raw, 'current')
    folder = journal._directory(args.store, scope)
    receipts = journal._receipt_dir(args.store, scope)
    _, old, latest = journal._head(folder, receipts, scope, args.expected)
    journal.need(latest and all(old[k] == scope[k] for k in journal.CURRENT)
                 and list(old['sources']) == list(scope['sources']), 'scope')
    return latest


def _issue(args, scope, raw):
    folder = journal._directory(args.store, scope)
    with journal._task_lock(folder, writing=False):
        latest = _head(args, scope, raw)
        for src in scope['sources'].values():
            path = journal._checked_base(args.root / src['path'])
            journal.need(path.is_file() and path.stat().st_nlink == 1, 'source')
        issued = cards.view(args, scope, args.expected)
        journal.need(issued['anchor'] == args.anchor and _head(args, scope, raw) == latest, 'anchor')
        return latest, issued


def _publish(args, scope, raw, latest, issued, parent, result):
    """Stage a complete file and link it exclusively. Count the link before any cleanup."""
    data = (json.dumps(issued, ensure_ascii=False, separators=(',', ':')) + '\n').encode('utf-8')
    journal.need(len(data) <= min(4096, cards.LIMIT), 'card')
    tmp = '.card-' + secrets.token_hex(16) + '.tmp'
    directory = args.card.parent
    dst = args.card.name
    fd = None
    if os.name == 'posix':
        fd = os.open(directory, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY)
    else:
        tmp, dst = directory / tmp, args.card
    try:
        if fd is not None:
            journal.need(os.path.samestat(os.fstat(fd), parent), 'directory')
        journal.need(os.path.samestat(_target(args), parent), 'directory')
        stage = os.open(tmp, os.O_CREAT | os.O_EXCL | os.O_WRONLY | getattr(os, 'O_BINARY', 0),
                        0o600, dir_fd=fd)
        try:
            with os.fdopen(stage, 'wb') as stream:
                stream.write(data)
                stream.flush()
                os.fsync(stream.fileno())
            folder = journal._directory(args.store, scope)
            with journal._task_lock(folder, writing=False):
                journal.need(_head(args, scope, raw) == latest, 'state')
                journal.need(os.path.samestat(_target(args), parent), 'directory')
                os.link(tmp, dst, src_dir_fd=fd, dst_dir_fd=fd)
                result['writes'] = 1
                result['reason'] = 'published_recheck_required'
        finally:
            os.unlink(tmp, dir_fd=fd)
        if fd is not None:
            os.fsync(fd)
    finally:
        if fd is not None:
            os.close(fd)


def recover(*, root, store, current, card, expected, anchor, goal, apply=False, validate=None,
            approved_current=None):
    """Recheck caller approval, current grant, journal and live evidence on both passes.

    The optional trusted validator raises on any changed approval. The caller supplies
    independent original pins. A blocked result with writes=1 preserves the publication
    for inspection. Separate evidence files and the journal have no joint transaction.
    """
    generation = expected if type(expected) is int and expected > 0 else None
    result = dict(decision='blocked', reason='invalid_arguments', generation=generation, writes=0)
    try:
        journal.need(generation and type(apply) is bool and type(goal) is str, 'inputs')
        cards._check_digest(anchor)
        args = SimpleNamespace(root=Path(root).absolute(), store=Path(store).absolute(),
                               current=Path(current).absolute(), card=Path(card).absolute(),
                               expected=expected, anchor=anchor, goal=goal)
        result['reason'] = 'check_approval'
        if validate is not None:
            validate()
        result['reason'] = 'check_layout'
        parent = _target(args)
        result['reason'] = 'check_scope'
        raw = _read(args.current, 1 << 20)
        if approved_current is not None:
            journal.need(type(approved_current) is bytes and raw == approved_current, 'approval')
        scope = json.loads(raw.decode('utf-8'), object_pairs_hook=journal._pairs)
        journal.validate(scope)
        journal.need(scope['goal'] == goal and set(scope['read']) == scope['sources'].keys(), 'grant')
        result['reason'] = 'check_state_or_sources'
        latest, issued = _issue(args, scope, raw)
        result['reason'] = 'card_conflict'
        present = _present(args.card, issued)
        if apply and not present:
            result['reason'] = 'recheck_required'
            if validate is not None:
                validate()
            journal.need(_issue(args, scope, raw) == (latest, issued), 'changed')
            result['reason'] = 'publication_failed'
            _publish(args, scope, raw, latest, issued, parent, result)
        if not result['writes']:
            result['reason'] = 'recheck_required'
        if validate is not None:
            validate()
        journal.need(os.path.samestat(_target(args), parent), 'layout')
        journal.need(_issue(args, scope, raw) == (latest, issued), 'changed')
        journal.need(_present(args.card, issued) == bool(present or result['writes']), 'card')
        decision = 'already_present' if present else 'reissued' if apply else 'would_reissue'
        result.update(decision=decision, reason='same_generation_verified')
    except Exception:
        # The host's exception text and any unverified material stay local.
        pass
    return result
