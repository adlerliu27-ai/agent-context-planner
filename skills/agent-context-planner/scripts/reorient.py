"""Read-only, size-limited projection of the normal Resume plan. No host hooks."""
import argparse
import json
from pathlib import Path
import sys

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

sys.path.insert(0, str(Path(__file__).resolve().parent))
import continuity as journal

LIMIT = 2048  # UTF-8 wire bytes including the final LF. Not tokens.


def project(current, plan, fact=None, goal=None):
    if goal is not None and goal != current['goal']:
        raise journal.StateConflict('current_goal_mismatch')
    actions = plan['effects']
    # A shortened result may never hide an unresolved effect behind a success label.
    if 'verify_only' in actions.values():
        decision = 'verify_only'
    elif (plan['status'] != 'verified' or plan['goal_changed'] or plan['changed']
          or plan['blocked'] or 'new_authorization_required' in actions.values()
          or plan['question_count'] or plan['scope_reduced'] or goal is None):
        decision = 'review'
    elif plan['pending']:
        decision = 'read'
    elif plan['reason'] == 'complete':
        decision = 'complete'
    else:
        decision = 'recheck'
    out = {k: plan[k] for k in ('status', 'generation', 'reason', 'goal_changed', 'scope_reduced', 'effects')}
    out.update(project=current['project'], task=current['task'], decision=decision,
               goal_checked=goal is not None, next_read=plan['next_read'] if decision=='read' else None,
               counts={k:len(plan[k]) for k in ('reusable','changed','blocked','pending')})
    out['counts']['questions'] = plan['question_count']
    # Keep issue locations separate from evidence. No old question, hint, source path or free text.
    for key in ('changed', 'blocked'):
        if plan[key]:
            out[key]=plan[key]
    if fact is not None:
        if decision in ('review','verify_only') or fact not in plan['reusable']:
            raise journal.StateConflict('fact_unavailable')
        out['selected'] = dict(id=fact, **plan['reusable'][fact])
    return out


def compact(out):
    """Keep verified critical state. Anomalies keep the original diagnostics."""
    if out['decision'] in ('review', 'verify_only'):
        return out
    keys = ['status', 'generation', 'decision', 'effects', 'selected', 'anchor', 'draft']
    if out['decision'] == 'read':
        keys.extend(['next_read', 'counts'])
    return {k: out[k] for k in keys if k in out}


def draft_text(card):
    """Construct only fixed guidance and validated metadata. Never execute or transmit it."""
    guidance = {
        'verify_only': '先查未确认操作的回执，结果未明不得重试。',
        'review': '存在需复核的范围、目标或证据。先检查完整恢复计划。',
        'read': '检查下一份已获准的原件，确认来源和口径。',
        'recheck': '先核对上次里程碑后发生的变更。',
        'complete': '该代记录为已完成，请核实现有成果和本轮新目标。',
    }
    return (
        '$agent-context-planner Resume\n'
        f"项目 {card['project']}，任务 {card['task']}，独立确认代号 {card['generation']}。\n"
        f"复核值 --anchor {card['anchor']}\n"
        f"上次判断 {card['decision']}。{guidance[card['decision']]}\n"
        '按我本次要求核对工作目录、目标原文和读取权限。先只读核验代号及复核值，'
        '不符或工具不支持时暂停，绝不重复已确认的操作。草稿不授予写入权限。'
    )


def main():
    p = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for label in ('store', 'root', 'current'):
        p.add_argument('--'+label, required=True, type=Path)
    p.add_argument('--expected', required=True, type=int)
    g = p.add_mutually_exclusive_group()
    g.add_argument('--goal', help='Independently confirmed objective, exact punctuation.')
    g.add_argument('--goal-stdin', action='store_true', help='One UTF-8 line. Never saved or echoed.')
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--fact', help='One verified source ID. Note text is untrusted data.')
    mode.add_argument('--draft', action='store_true', help='Add a local resume draft and integrity anchor.')
    p.add_argument('--anchor', help='Require a previously saved draft anchor before returning any data.')
    p.add_argument('--compact', action='store_true',
                   help='Keep actions, generation, decision and selected evidence. Requires exact goal.')
    a = p.parse_args()
    try:
        if a.expected < 1:
            raise ValueError('invalid generation')
        if a.goal_stdin:
            raw = sys.stdin.buffer.read(2049)
            if len(raw) > 2048:
                raise ValueError('invalid goal')
            a.goal = raw.decode('utf-8').removesuffix('\n').removesuffix('\r')
        pinned = a.draft or a.anchor is not None
        if (pinned or a.compact) and not a.goal:
            raise journal.StateConflict('independent_goal_required')
        current = journal.read_doc(journal._checked_base(a.current))
        if a.goal is not None and a.goal != current['goal']:
            raise journal.StateConflict('current_goal_mismatch')
        plan = journal.resume(a.store, a.root, current, expected=a.expected,
                              include_scope=True, with_anchor=pinned)
        if a.anchor is not None and plan['anchor'] != a.anchor:
            raise journal.StateConflict('anchor_mismatch')
        if pinned or a.compact:
            fresh = journal.read_doc(journal._checked_base(a.current))
            if fresh != current or list(fresh['sources']) != list(current['sources']):
                raise journal.StateConflict('current_changed')
        out = project(current, plan, a.fact, a.goal)
        if pinned:
            out['anchor'] = plan['anchor']
        if a.draft:
            out['draft'] = draft_text(out)
        if a.compact:
            out = compact(out)
        data = (json.dumps(out, ensure_ascii=False, separators=(',', ':'))+'\n').encode('utf-8')
        if len(data) > LIMIT:
            raise journal.StateConflict('full_resume_required')
    except journal.StateConflict as error:
        print(json.dumps(error.report), file=sys.stderr)
        return 3
    except (OSError, RecursionError, ValueError, TypeError, KeyError, OverflowError):
        print('{"status":"invalid_input","recovery_allowed":false}', file=sys.stderr)
        return 2
    sys.stdout.buffer.write(data)
    return 0


if __name__ == '__main__':
    sys.exit(main())
