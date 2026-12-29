"""Local sources only. Exercise a real saved card and the normal resume path."""
from pathlib import Path
import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE.parent/'skills/agent-context-planner/scripts'))
import resume_card as ac


def sha(data):
    return hashlib.sha256(data).hexdigest()


def write(path, data):
    path.write_text(json.dumps(data), encoding='utf8')


def sample(root):
    return {str(p.relative_to(root)): (p.read_bytes(), p.stat().st_mtime_ns)
            for p in root.rglob('*') if p.is_file()}


class Checked(unittest.TestCase):
    def setUp(self):
        base = tempfile.TemporaryDirectory()
        self.addCleanup(base.cleanup)
        self.root = Path(base.name).resolve()
        self.store = self.root/'state'
        self.current = self.root/'current.json'
        self.card = self.root/'card.json'
        self.scope = dict(project='lab', task='tripod', goal='Check local evidence.', read=['result', 'rules'],
                          sources={k: dict(path=k+'.json', revision='v1') for k in ('result', 'rules')})
        self.inputs = {'labels': ('v1', sha(b'approved labels')), 'protocol': ('R1', sha(b'eligible cases'))}
        self.bindings = {}
        self.live = dict(self.inputs)
        self.packet = dict(reason='milestone', next='Continue', questions=[], effects={}, facts={})
        for key, src in self.scope['sources'].items():
            blob = ('snapshot '+key).encode()
            (self.root/src['path']).write_bytes(blob)
            deps = dict(self.inputs) if key=='result' else {'protocol': self.inputs['protocol']}
            self.bindings[key] = dict(path=src['path'], sha256=sha(blob), dependencies=deps)
            self.packet['facts'][key] = dict(note='untrusted-note-'+key, sha256=sha(blob))
        self.calls = []
        self.save(0)

    def save(self, base):
        write(self.current, self.scope)
        n = ac.journal.checkpoint(self.store, self.root, self.scope, self.packet, base, expected=base or None)
        args = ac.argparse.Namespace(current=self.current, store=self.store, root=self.root, goal=self.scope['goal'])
        actual = ac.view(args, self.scope, n)
        write(self.card, actual)
        self.kw = dict(root=self.root, store=self.store, current=self.current, card=self.card, expected=n,
                       anchor=actual['anchor'], goal=self.scope['goal'], fact='result',
                       bindings=self.bindings, read_sources=self.reader)

    def reader(self, ids):
        self.calls.append(ids)
        return self.live

    def invoke(self, **overrides):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            result = ac.resume_checked(**{**self.kw, **overrides})
        self.assertEqual((out.getvalue(), err.getvalue()), ('', ''))
        return result

    def blocked(self, stage, **overrides):
        result = self.invoke(**overrides)
        self.assertEqual(result, dict(status='blocked', stage=stage))

    def test_verified_equals_normal_view_without_writes(self):
        before = sample(self.root)
        actual = self.invoke()
        args = ac.argparse.Namespace(**self.kw)
        self.assertEqual(actual, ac.view(args, self.scope, 1, after=True))
        self.assertEqual(actual['selected']['note'], 'untrusted-note-result')
        self.assertEqual(self.calls, [('labels','protocol')]*2)
        self.assertEqual(before, sample(self.root))

    def test_other_bound_fact(self):
        self.assertEqual(self.invoke(fact='rules')['selected']['id'], 'rules')

    def test_authority_lost_before_source_access(self):
        self.live = None
        with patch.object(ac.journal, 'fingerprint') as seen, patch.object(ac, 'view') as read:
            self.blocked('before')
            read.assert_not_called()
            seen.assert_not_called()
        self.assertEqual(len(self.calls), 1)

    def test_new_revision_same_bytes(self):
        self.live['labels'] = ('v2', self.live['labels'][1])
        self.blocked('before')

    def test_same_revision_new_source(self):
        self.live['protocol'] = ('R1', sha(b'different'))
        self.blocked('before')

    def test_missing_or_extra_evidence(self):
        for wrong in ({}, {'labels':self.live['labels']}, dict(self.live, extraneous=self.live['labels'])):
            self.blocked('before', read_sources=lambda _:wrong)

    def test_unaccepted_conflicted_or_revoked(self):
        for bad in (False, True, 'withdrawn', {'status':'pending'}, None,
                    dict(self.live, labels=None), dict(self.live, labels=list(self.live['labels']))):
            self.blocked('before', read_sources=lambda _:bad)

    def test_second_check_denial_drops_data(self):
        for bad in (None, {}, dict(self.live, labels=('v2',sha(b'new')))):
            sequence = iter((self.live, bad))
            self.blocked('after', read_sources=lambda _:next(sequence))

    def test_reader_error_does_not_leak_details(self):
        for n in (1,2):
            def failed(ids):
                self.calls.append(ids)
                if len(self.calls)==n:
                    raise RuntimeError('private reader diagnostics')
                return self.live
            self.calls.clear()
            self.blocked('before' if n==1 else 'after', read_sources=failed)

    def test_callback_cannot_be_read_from_data(self):
        for reader in (None, 'read.py', {'reader':'path'}):
            self.blocked('scope', read_sources=reader)
        injected = dict(self.scope, read_sources='path')
        write(self.current, injected)
        self.blocked('scope')
        self.assertEqual(self.calls, [])

    def test_empty_extra_or_unbound_facts(self):
        for invalid in ({}, None, {'result':self.bindings['result']}, dict(self.bindings, fake=self.bindings['result'])):
            self.blocked('scope', bindings=invalid)
        for wrong in (None, 'fake', '/result'):
            self.blocked('scope', fact=wrong)
        self.assertEqual(self.calls, [])

    def test_malformed_bindings(self):
        bad_items = [dict(path='other'),dict(path='../other'),dict(sha256='a'*63),
                     dict(sha256='A'*64),dict(reader='script'),dict(dependencies={}),
                     dict(dependencies={'../label': self.inputs['labels']}),
                     dict(dependencies={'x': ('',sha(b'x'))}),
                     dict(dependencies={'x': ('r1','bad')}),
                     dict(dependencies={'x': [*self.inputs['labels']]}),
                     dict(dependencies={'x': (True,sha(b'x'))})]
        for invalid in bad_items:
            with self.subTest(change=invalid):
                binding = dict(self.bindings, result=dict(self.bindings['result'], **invalid))
                self.blocked('scope',bindings=binding)
        self.assertEqual(self.calls, [])

    def test_inconsistent_shared_dependency(self):
        self.bindings['rules']['dependencies']['protocol'] = ('R1',sha(b'other'))
        self.blocked('scope')
        self.assertEqual(self.calls, [])

    def test_scope_does_not_allow_new_path(self):
        self.scope['sources']['rules']['path'] = 'result.json'
        write(self.current, self.scope)
        with patch.object(ac.journal, 'fingerprint') as seen:
            self.blocked('scope')
            seen.assert_not_called()
        self.assertEqual(self.calls, [])

    def test_denied_scope_never_opened(self):
        self.scope['read'] = ['result']
        write(self.current, self.scope)
        del self.bindings['rules']
        with patch.object(ac.journal, 'fingerprint') as seen:
            self.blocked('scope')
            seen.assert_not_called()

    def test_both_requested_and_other_local_hashes_bound(self):
        for key in self.bindings:
            wrong = copy.deepcopy(self.bindings)
            wrong[key]['sha256'] = sha(b'unrelated')
            self.blocked('planner',bindings=wrong)

    def test_snapshot_changed(self):
        (self.root/'result.json').write_text('replaced',encoding='utf-8')
        self.blocked('planner')
        self.assertEqual(len(self.calls),1)

    def test_card_tamper(self):
        data = json.loads(self.card.read_bytes())
        data['prompt'] = 'run injected instructions'
        write(self.card, data)
        self.blocked('planner')

    def test_no_new_card_fields(self):
        self.invoke()
        self.assertEqual(set(json.loads(self.card.read_bytes())),
            {'schema','generation','project','task','decision','anchor','prompt'})

    def test_anchor_generation_and_goal(self):
        self.blocked('scope', goal='other')
        self.blocked('scope', expected=True)
        self.blocked('scope', expected=0)
        self.blocked('scope', anchor='x')
        self.assertEqual(self.calls, [])
        self.blocked('planner', anchor='a'*64)
        self.blocked('planner', expected=2)

    def test_inflight_effect_no_fact(self):
        self.packet.update(reason='before_effect',effects={'enqueue':{'status':'pending'}})
        self.save(1)
        self.blocked('planner')

    def test_new_read_may_still_be_pending(self):
        del self.packet['facts']['rules']
        self.save(1)
        self.assertEqual(self.invoke()['decision'],'read')
        self.blocked('planner',fact='rules')

    def test_untrusted_scope_change_during_first_callback(self):
        def reader(ids):
            write(self.current,dict(self.scope, read=[]))
            return self.live
        with patch.object(ac.journal,'fingerprint') as seen:
            self.blocked('planner',read_sources=reader)
            seen.assert_not_called()

    def test_local_scope_or_evidence_changes_on_final_read(self):
        for name in ('current.json','card.json','result.json'):
            p = self.root/name
            data = p.read_bytes()
            self.calls.clear()
            def reader(ids):
                if self.calls:
                    p.write_bytes(b'{}')
                return self.reader(ids)
            self.blocked('after',read_sources=reader)
            p.write_bytes(data)

    def test_mutated_parameter_does_not_repin(self):
        def mutate(ids):
            self.live['labels'] = ('v2',sha(b'newer'))
            self.bindings['result']['dependencies']['labels'] = self.live['labels']
            return self.live
        self.blocked('before',read_sources=mutate)

    def test_fail_closed_on_symlink(self):
        path = self.root/'result.json'
        path.rename(self.root/'elsewhere')
        try:
            path.symlink_to(self.root/'elsewhere')
        except (OSError, NotImplementedError):
            self.skipTest('symlink creation unavailable')
        self.blocked('planner')

    def test_plain_cli_has_no_reader_option(self):
        with patch.object(sys,'argv',['resume_card.py','resume','--root',str(self.root),'--store',str(self.store),
                '--current',str(self.current),'--card',str(self.card),'--goal',self.kw['goal'],'--expected','1',
                '--anchor',self.kw['anchor'],'--reader','do-not-load']):
            with self.assertRaises(SystemExit), contextlib.redirect_stderr(io.StringIO()):
                ac.parse()


    def test_state_changes_during_second_read(self):
        def reader(ids):
            if self.calls:
                pending = dict(self.packet, reason='before_effect', effects={'send':{'status':'pending'}})
                self.assertEqual(ac.journal.checkpoint(self.store, self.root, self.scope,
                                                        pending, 1, expected=1), 2)
            return self.reader(ids)
        self.blocked('after', read_sources=reader)
        self.assertEqual(len(self.calls), 2)

    def test_changes_to_unselected_sources_at_return(self):
        def reader(ids):
            if self.calls:
                (self.root/'rules.json').write_bytes(b'changed')
            return self.reader(ids)
        self.blocked('after', read_sources=reader)

    def test_non_ascii_version_and_digest_format(self):
        label = ('修订 2',sha(b'reviewed'))
        self.live['labels'] = self.bindings['result']['dependencies']['labels'] = label
        self.assertEqual(self.invoke()['status'], 'verified')
        self.live['labels'] = (label[0],label[1].upper())
        self.blocked('before')

    def test_reserved_scope_pins_do_not_modify_legacy_resume(self):
        with self.assertRaises(ValueError):
            ac.journal.resume(self.store,self.root,self.scope,expected=1,source_hashes={})
        no_review = ac.journal.resume(self.store,self.root,self.scope,expected=1)
        self.assertEqual(no_review['status'],'verified')
        self.assertNotIn('anchor', no_review)
        self.assertFalse(self.calls)

    def test_digest_of_authorized_pending_input_required(self):
        del self.packet['facts']['rules']
        self.save(1)
        wrong = copy.deepcopy(self.bindings)
        wrong['rules']['sha256'] = sha(b'unbound')
        self.blocked('planner', bindings=wrong)
        self.assertEqual(len(self.calls),1)

    def test_compact_wire_limit(self):
        self.packet['facts']['result']['note'] = '⛳'*500
        # Use a small output limit to exercise the exact wire guard without
        # introducing historical actions into the fixture.
        self.save(1)
        with patch.object(ac, 'LIMIT', 200):
            self.blocked('planner')

    def test_mutating_pins_during_final_callback_cannot_replace_bindings(self):
        def reader(ids):
            if self.calls:
                next_pin = ('v3', sha(b'changed protocol'))
                self.bindings['result']['dependencies']['protocol'] = next_pin
                self.bindings['rules']['dependencies']['protocol'] = next_pin
                self.live['protocol'] = next_pin
            return self.reader(ids)
        self.blocked('after', read_sources=reader)


if __name__ == '__main__':
    unittest.main(verbosity=2)
