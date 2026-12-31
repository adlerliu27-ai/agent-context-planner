"""Pure save advice. The caller verifies scope, journal head, evidence and proof provenance."""
import continuity as journal


def _plain(value, depth=3):
    """Only exact JSON types occurring in a snapshot. Bound nesting before comparisons."""
    if value is None or type(value) is str:
        return True
    if depth <= 0:
        return False
    if type(value) is list:
        return all(_plain(item, depth - 1) for item in value)
    if type(value) is dict:
        return all(type(k) is str and _plain(v, depth - 1) for k, v in value.items())
    return False


def _changes(old, new):
    return sum(old.get(k) != new.get(k) for k in old.keys() | new.keys())


def _proof_matches(old, new, proof):
    if type(proof) is not dict or not _plain(proof):
        return False
    try:
        journal.validate(dict(old, effects=proof), saved=True)
    except ValueError:
        return False
    prior = old['effects']
    for op, row in proof.items():
        if op not in prior or row['status'] == 'pending' or row != new['effects'].get(op):
            return False
        if prior[op]['status'] != 'pending' and prior[op] != row:
            return False
    return True


def advice(old, current, packet=None, proof=None):
    """Compare a verified snapshot with an optional complete EXTRA packet.

    Only the caller can supply independently verified outcomes in proof. Neither
    packet nor proof authorizes any action. All reports contain metadata only.
    """
    diff = {}

    def result(choice, reason):
        return dict(recommendation=choice, reason=reason, diff=diff, writes=0, execute=False)

    try:
        if not _plain(old) or not _plain(current):
            return result('review', 'invalid_scope_or_snapshot')
        journal.validate(old, saved=True)
        journal.validate(current)
    except ValueError:
        return result('review', 'invalid_scope_or_snapshot')

    diff['goal'] = old['goal'] != current['goal']
    diff['scope'] = (any(old[k] != current[k] for k in journal.CURRENT - {'goal'})
                     or list(old['sources']) != list(current['sources']))
    if diff['goal']:
        return result('review', 'goal_changed')
    if diff['scope']:
        return result('review', 'scope_changed')
    if current['sources'].keys() - set(current['read']):
        return result('review', 'outside_read_scope')

    if packet is None:
        new = old
    else:
        if type(packet) is not dict or not _plain(packet) or packet.keys() != journal.EXTRA:
            return result('review', 'invalid_packet')
        new = {**current, **packet}
        try:
            journal.validate(new, saved=True)
        except ValueError:
            return result('review', 'invalid_packet')

    diff.update({k: old[k] != new[k] for k in ('questions', 'next', 'reason')})
    diff.update({k: _changes(old[k], new[k]) for k in ('facts', 'effects')})
    prior, proposed = old['effects'], new['effects']
    if proof is None:
        proof = {}
    if not _proof_matches(old, new, proof):
        return result('verify_only', 'receipt_disagreement')

    # A proposal may never replace a settled receipt, even with corroboration.
    for op, original in prior.items():
        row = proposed.get(op)
        if row and original['status'] != 'pending' and row['status'] != 'pending' and row != original:
            return result('verify_only', 'receipt_disagreement')

    try:
        action, waiting = journal.effect_transition(new, old)
    except journal.StateConflict as exc:
        if exc.report['status'] == 'verify_prior_effect':
            return result('verify_only', 'verify_prior_effect')
        return result('review', exc.report['status'])
    except ValueError:
        return result('review', 'effect_history_changed')

    if action == 'record_outcome':
        op = next(k for k in prior if prior[k] != proposed[k])
        if proof.get(op) != proposed[op]:
            return result('verify_only', 'independent_receipt_required')
        if any(other != op and row.get('receipt') == proposed[op]['receipt']
               for other, row in prior.items()):
            return result('verify_only', 'receipt_already_used')
        if diff['facts'] or diff['questions']:
            return result('review', 'separate_receipt_update')
    elif waiting and action != 'before_effect':
        return result('verify_only', 'pending_effect')

    if old['facts'].keys() - new['facts'].keys():
        return result('review', 'facts_removed')
    if action == 'record_outcome':
        return result('after_effect', 'verified_outcome')
    if any(e['status'] == 'not_executed' for e in prior.values()):
        return result('review', 'new_authorization_required')
    if old['reason'] == 'complete' and new['reason'] != 'complete':
        return result('review', 'confirm_reopen')
    if old['questions'] and new['reason'] == 'complete':
        return result('review', 'confirm_question_resolution')
    if old['questions'] and not diff['questions']:
        return result('review', 'open_questions')
    if action == 'before_effect':
        if old['questions'] or new['questions']:
            return result('review', 'open_questions')
        return result('before_effect', 'new_pending_effect')

    if new['reason'] == 'complete':
        if new['facts'].keys() != set(current['read']):
            return result('review', 'incomplete_facts')
        if diff['reason']:
            return result('checkpoint', 'explicit_completion')
    for field in ('facts', 'questions', 'next'):
        if diff[field]:
            return result('checkpoint', field + '_changed')
    return result('reuse', 'pause_only' if diff['reason'] else 'no_change')
