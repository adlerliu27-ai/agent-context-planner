"""Exercise explicit handoff commands in fresh processes with synthetic evidence."""
from contextlib import contextmanager
from hashlib import sha256
import os
import stat
from unittest.mock import patch
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

SCRIPTS = Path(__file__).resolve().parents[1] / 'skills/agent-context-planner/scripts'
sys.path.insert(0, str(SCRIPTS))
import continuity as journal
import resume_card
import handoff


def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False) + '\n').encode('utf-8')
    path.write_bytes(raw)
    return sha256(raw).hexdigest()


class HandoffV4(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve() / 'demo bundle'
        self.files, self.store = self.home / 'files', self.home / 'state'
        self.files.mkdir(parents=True)
        self.card, self.proposal = self.home / 'card.json', self.home / 'proposal.json'
        self.task = dict(project='demo', task='guide', goal='Review the guide. 复核指南。')
        self.graph = {'raw': [], 'guide': ['raw'], 'index': []}
        sources, facts = {}, {}
        for key in self.graph:
            path = self.files / (key + '.txt')
            path.write_bytes((key + ' v1\n').encode())
            sources[key] = dict(path=path.name, revision='v1')
            facts[key] = dict(note='Synthetic observation ' + key, sha256=journal.fingerprint(self.files, path.name))
        self.scope = dict(**self.task, sources=sources, read=list(self.graph))
        write(self.home / 'current.json', self.scope)
        steps = [dict(produces=[key], inputs=deps) for key, deps in self.graph.items()]
        write(self.home / 'export.json', dict(schema='acp-workflow-1', tasks=[dict(**self.task, steps=steps)]))
        self.packet = dict(reason='milestone', next='Check index.', questions=[], effects={}, facts=facts)
        self.assertEqual(journal.checkpoint(self.store, self.files, self.scope, self.packet, 0), 1)
        self.approve(1)

    def approve(self, n):
        args = SimpleNamespace(store=self.store, root=self.files,
                               current=self.home / 'current.json', goal=self.task['goal'])
        card = resume_card.view(args, self.scope, n)
        write(self.card, card)
        self.review = dict(schema='acp-review-1', **self.task, generation=n,
                           anchor=card['anchor'], requires=self.graph)
        self.pin = write(self.home / 'review.json', self.review)

    def tree(self):
        return {p.relative_to(self.home): p.read_bytes() for p in self.home.rglob('*') if p.is_file()}

    def call(self, cmd, decision, *options, stdin=b'', created=None):
        before = self.tree()
        run = subprocess.run([sys.executable, '-I', '-X', 'utf8', '-B', '-S', SCRIPTS / 'handoff.py',
                              cmd, '--pin', self.pin, *options], cwd=self.home, input=stdin,
                             capture_output=True, timeout=30)
        self.assertEqual(run.stderr, b'')
        out = json.loads(run.stdout)
        self.assertEqual(out['decision'], decision, out)
        self.assertEqual(run.returncode, 3 if decision in ('review', 'blocked', 'verify_only') else 0)
        self.assertIs(out['execute'], False)
        self.assertEqual(out['writes'], int(created is not None))
        after = self.tree()
        if created is not None:
            self.assertNotIn(Path(created), before)
            self.assertIn(Path(created), after)
            del after[Path(created)]
        self.assertEqual(before, after)
        return out

    def test_minimal_resume_and_goal_change(self):
        goal = self.task['goal'].encode('utf-8')
        out = self.call('resume', 'ready', '--goal-stdin', '--fact', 'guide', stdin=goal + b'\r\n')
        self.assertEqual((out['checked'], out['excluded']), (2, 1))
        self.assertNotIn('untrusted_note', out)
        delta = self.call('resume', 'review', '--goal-stdin', stdin=goal + b'!')
        self.assertEqual(delta['next_check'], 'confirm_current_goal')
        (self.files / 'raw.txt').write_bytes(b'v2')
        stale = self.call('resume', 'review', '--fact', 'guide', '--include-note')
        self.assertEqual(stale['first_review'], 'raw')
        self.assertNotIn('untrusted_note', stale)
        self.assertEqual(self.call('resume', 'ready', '--fact', 'index')['checked'], 1)

    def test_reason_alone_does_not_trigger_a_save(self):
        self.assertEqual(self.call('advise', 'advisory')['recommendation'], 'reuse')
        write(self.proposal, dict(self.packet, reason='quota'))
        same = self.call('advise', 'advisory', '--packet', self.proposal)
        self.assertEqual(same['recommendation'], 'reuse')
        self.assertNotIn('intent', same)
        write(self.proposal, dict(self.packet, next='Review new wording.'))
        changed = self.call('advise', 'advisory', '--packet', self.proposal)
        self.assertEqual((changed['recommendation'], changed['expected_if_committed']), ('checkpoint', 2))

    def test_missing_card_requires_explicit_repair(self):
        original = json.loads(self.card.read_bytes())
        self.card.unlink()
        self.assertEqual(self.call('resume', 'review')['reason'], 'check_missing_card')
        self.call('repair', 'would_reissue')
        self.call('repair', 'reissued', '--apply', created='card.json')
        self.assertEqual(json.loads(self.card.read_bytes()), original)
        self.call('repair', 'already_present', '--apply')

    def test_interruption_after_commit_uses_prior_intent(self):
        packet = dict(self.packet, next='Proofread the new index.')
        write(self.proposal, packet)
        intent = self.call('advise', 'advisory', '--packet', self.proposal)['intent']
        # Simulate a separate authorized save followed by loss of the card response.
        self.assertEqual(journal.checkpoint(self.store, self.files, self.scope, packet, 1, expected=1), 2)
        self.call('repair', 'blocked', '--intent', '0' * 64, '--apply')
        self.call('repair', 'would_reissue', '--intent', intent)
        self.call('repair', 'reissued', '--intent', intent, '--apply', created='card-2.json')
        self.assertEqual(self.call('resume', 'ready', '--intent', intent)['generation'], 2)

    def test_pending_operation_requires_independent_proof(self):
        pending = dict(self.packet, reason='before_effect', effects={'send': dict(status='pending')})
        write(self.proposal, pending)
        self.assertEqual(self.call('advise', 'advisory', '--packet', self.proposal)['recommendation'],
                         'before_effect')
        self.assertEqual(journal.checkpoint(self.store, self.files, self.scope, pending, 1, expected=1), 2)
        self.approve(2)
        self.assertEqual(self.call('resume', 'verify_only')['first_unverified'], 'send')
        effects = {'send': dict(status='confirmed', receipt='demo_receipt')}
        write(self.proposal, dict(pending, reason='after_effect', effects=effects))
        self.call('advise', 'verify_only', '--packet', self.proposal)
        proof = self.home / 'observations.json'
        scope = {k: self.review[k] for k in ('project', 'task', 'generation', 'anchor')}
        pin = write(proof, dict(schema='acp-observations-1', **scope, effects=effects))
        options = ['--packet', self.proposal, '--proof', proof, '--proof-pin']
        self.call('advise', 'blocked', *options, '0' * 64)
        self.assertEqual(self.call('advise', 'advisory', *options, pin)['recommendation'], 'after_effect')
        self.call('resume', 'verify_only')



class HistoryMetadata(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.archive = self.root / 'demo/task'
        self.folder = self.archive / 'checkpoints'
        self.receipts = self.root / '.receipts/demo/task'
        self.folder.mkdir(parents=True)
        self.receipts.mkdir(parents=True)
        self.targets = [self.folder / '00000001.json', self.receipts / '00000001.json',
                        self.archive / '.receipt-mode', self.root / '.adoption']
        for target in self.targets:
            target.write_bytes(b'fixture')

    def guard(self):
        handoff.guard_history(self.folder, self.receipts)

    def test_directory_entry_without_link_count(self):
        # Equivalent to Windows DirEntry.stat. Real file metadata remains intact.
        @contextmanager
        def entries(folder):
            with os.scandir(folder) as items:
                yield (SimpleNamespace(name=i.name, path=i.path,
                       stat=lambda **kwargs: SimpleNamespace(st_mode=stat.S_IFREG,
                       st_ino=0, st_dev=0, st_nlink=0, st_file_attributes=0)) for i in items)
        with patch.object(handoff, 'os', SimpleNamespace(scandir=entries, stat=os.stat)):
            self.guard()

    def test_reject_multiple_names_at_each_location(self):
        alias = self.root / 'second'
        for path in self.targets:
            with self.subTest(file=path.name):
                os.link(path, alias)
                try:
                    with self.assertRaisesRegex(handoff.wf.Pause, 'history_alias'):
                        self.guard()
                finally:
                    alias.unlink()
                self.guard()

    def rejected_attribute(self, links, flags):
        def direct(path, *, follow_symlinks):
            self.assertFalse(follow_symlinks)
            return SimpleNamespace(st_mode=stat.S_IFREG, st_nlink=links, st_file_attributes=flags)
        with patch.object(handoff, 'os', SimpleNamespace(scandir=os.scandir, stat=direct)):
            with self.assertRaisesRegex(handoff.wf.Pause, 'history_alias'):
                self.guard()

    def test_direct_zero_count_still_refused(self):
        self.rejected_attribute(0, 0)

    def test_direct_reparse_attribute_still_refused(self):
        self.rejected_attribute(1, stat.FILE_ATTRIBUTE_REPARSE_POINT)

    def test_directory_instead_of_snapshot_refused(self):
        (self.folder / '00000002.json').mkdir()
        with self.assertRaisesRegex(handoff.wf.Pause, 'history_alias'):
            self.guard()

    def test_partial_publication_never_ignored(self):
        for parent in (self.folder, self.receipts, self.archive):
            residue = parent / '.pending-demo.tmp'
            residue.touch()
            with self.assertRaisesRegex(handoff.wf.Pause, 'publication_residue'):
                self.guard()
            self.assertTrue(residue.exists())
            residue.unlink()


if __name__ == '__main__':
    unittest.main()
