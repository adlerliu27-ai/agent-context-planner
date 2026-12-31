"""Exercise both public labs without a host installation or external model."""
from hashlib import sha256
import json
import stat
from types import SimpleNamespace
from unittest.mock import patch
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

ROOT = Path(__file__).resolve().parents[1]


class WorkspaceLabs(unittest.TestCase):
    def cli(self, module, *args, status=0, cp936=False):
        with TemporaryDirectory(prefix='acp-l-') as folder:
            home = Path(folder).resolve()
            env = dict(os.environ, TMPDIR=str(home), TEMP=str(home), TMP=str(home),
                       PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='0' if cp936 else '1',
                       PYTHONIOENCODING='cp936:strict' if cp936 else 'utf-8:strict')
            proc = subprocess.run([sys.executable, '-B', '-S', '-m', 'labs.' + module, *args],
                                  cwd=ROOT, env=env, capture_output=True, timeout=120)
            self.assertEqual(proc.returncode, status, proc.stderr)
            self.assertFalse(list(home.iterdir()), 'temporary workspace was left behind')
            if status:
                self.assertFalse(proc.stdout)
                return
            self.assertFalse(proc.stderr)
            self.assertNotIn(str(home).encode('utf-8'), proc.stdout)
            return proc.stdout.decode('ascii')

    def test_workspace_decisions(self):
        report = json.loads(self.cli('workspace', '--json'))
        self.assertEqual((report['sources'], report['partitions']), (241, 3))
        cases = {row['case']:row for row in report['cases']}
        self.assertEqual(len(cases), 13)
        for label, partitions, sources in [('whole', 3, 241), ('claim', 3, 4), ('glossary', 1, 2),
                                           ('move_approved', 3, 4), ('glossary_after_correction', 1, 2),
                                           ('glossary_after_withdrawal', 1, 2), ('permitted_history', 1, 2)]:
            case = cases[label]
            self.assertEqual((case['decision'], case['partitions'], case['distinct'], case['fingerprints']),
                             ('ready', partitions, sources, sources * 2))
        for label, why in [('move_pending','review_inventory'),('withdrawn','withdrawn'),
                           ('access_revoked','check_access'),('history_denied','check_history_access')]:
            case = cases[label]
            self.assertEqual((case['decision'], case['reason'], case['fingerprints'], case['affected']),
                             ('review', why, 0, 4))
        self.assertEqual((cases['old_pin']['decision'], cases['old_pin']['fingerprints']), ('blocked', 0))
        correction = cases['correction']
        self.assertEqual((correction['decision'], correction['affected'], correction['fingerprints']),
                         ('review', 4, 8))

    def test_workspace_bilingual_input_cp936(self):
        self.assertIn('move_approved', self.cli('workspace', cp936=True))

    def test_history_counts(self):
        data = json.loads(self.cli('history', '--sizes', '4', '10', '--json', cp936=True))
        self.assertEqual([r['generation'] for r in data['rows']], [4, 10])
        self.assertEqual(data['repeats'], 3)
        for row in data['rows']:
            parts = row['logical_bytes']
            self.assertEqual(set(parts), {'snapshots','receipts','controls','marker','evidence'})
            self.assertEqual(row['total_logical_bytes'], sum(parts.values()))
            self.assertEqual(parts['evidence'], 92)
            self.assertGreaterEqual(row['history_scans'], 2)
            self.assertEqual(len(row['cli_ms']), 3)
            self.assertEqual(row['median_ms'], sorted(row['cli_ms'])[1])
            self.assertLess(row['output_bytes'], 2048)
        self.assertGreater(data['rows'][1]['total_logical_bytes'], data['rows'][0]['total_logical_bytes'])

    def test_history_units(self):
        report = self.cli('history', '--sizes', '4')
        self.assertIn('Logical bytes', report)
        self.assertIn('tokens or quota', report)

    def test_history_bounds(self):
        for args in [('3',), ('1001',), ('4','4'), ('4','5','6','7')]:
            with self.subTest(args=args):
                self.cli('history', '--sizes', *args, status=2)



class WorkspaceMetadata(unittest.TestCase):
    def setUp(self):
        scripts = str(ROOT / 'skills/agent-context-planner/scripts')
        with patch.object(sys, 'path', [scripts] + sys.path):
            import workspace
        self.ws = workspace
        self.home = Path(self.enterContext(TemporaryDirectory())).resolve()
        self.file = self.home / 'note.txt'
        self.file.write_bytes(b'example')
        self.real = self.file.stat()

    def attrs(self, **changes):
        defaults = {k: getattr(self.real, k) for k in (
            'st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns', 'st_nlink')}
        defaults.update(st_birthtime_ns=1234, st_file_attributes=0)
        return SimpleNamespace(**{**defaults, **changes})

    def sample(self, fields=None, *, end=None, last=None, platform='nt'):
        # Only the module's filesystem facade changes, never the process platform.
        fd = self.attrs(**(fields or {}))
        observations = iter([fd, self.attrs(**end) if end is not None else fd])
        facade = SimpleNamespace(name=platform, fstat=lambda n: next(observations),
                                 path=os.path, stat=lambda *a, **kw: self.attrs())
        class Ops:
            def __getattr__(self, name):
                return getattr(facade, name) if hasattr(facade, name) else getattr(os, name)
        real_stat = Path.stat
        file = self.file
        paths = iter([self.attrs(), self.attrs(**(last or {}))]) if platform == 'nt' else iter([self.attrs()])
        def by_path(p, *args, **kw):
            if p == file and kw.get('follow_symlinks', True):
                return next(paths)
            return real_stat(p, *args, **kw)
        with patch.object(self.ws, 'os', Ops()), patch.object(Path, 'stat', by_path):
            return self.ws.fingerprint(self.home, file.name, {})

    def rejected(self, *args, **kwargs):
        with self.assertRaises(self.ws.wf.Pause):
            self.sample(*args, **kwargs)

    def test_windows_separate_clocks(self):
        first = self.sample(dict(st_ctime_ns=1))
        self.assertEqual(first[0], sha256(b'example').hexdigest())
        self.assertNotEqual(first, self.sample(dict(st_ctime_ns=2)))

    def test_handle_identity_must_match_path(self):
        for key in ('st_dev', 'st_ino', 'st_birthtime_ns'):
            with self.subTest(key=key):
                self.rejected({key:getattr(self.attrs(), key) + 1})

    def test_handle_size_and_modified_time_must_match(self):
        self.rejected(dict(st_size=99))
        self.rejected(dict(st_mtime_ns=self.real.st_mtime_ns + 1))

    def test_handle_clock_change_during_read(self):
        self.rejected(end=dict(st_ctime_ns=self.real.st_ctime_ns + 1))

    def test_path_clock_change_after_read(self):
        self.rejected(last=dict(st_ctime_ns=self.real.st_ctime_ns + 1))

    def test_link_count_at_every_step(self):
        for links in (0, 2):
            for step in ('fields','end','last'):
                with self.subTest(links=links, step=step):
                    self.rejected(**{step:dict(st_nlink=links)})

    def test_reparse_or_non_file_on_handle(self):
        self.rejected(dict(st_file_attributes=stat.FILE_ATTRIBUTE_REPARSE_POINT))
        self.rejected(dict(st_mode=stat.S_IFDIR))

    def test_real_renamed_source(self):
        moved = self.home / '已归档 reading.txt'
        self.file.rename(moved)
        result = self.ws.fingerprint(self.home, moved.name, {})
        self.assertEqual(result[0], sha256(b'example').hexdigest())


if __name__ == '__main__':
    unittest.main()
