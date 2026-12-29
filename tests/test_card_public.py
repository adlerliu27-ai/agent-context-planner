"""Isolated candidate black-box tests. All work directories are disposable."""
from pathlib import Path
import hashlib, json, os, subprocess, sys, tempfile, unittest
A=Path(__file__).resolve().parent
NEW=A.parent/'skills/agent-context-planner/scripts'
def read(p): return json.loads(p.read_bytes())
def sig(d): return {p.relative_to(d):(p.stat().st_mtime_ns,p.read_bytes()) for p in d.rglob('*') if p.is_file()}
def final(label='ok', state='confirmed'): return dict(status=state,receipt=label)
WAIT={'status':'pending'}

class Reliability(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root=Path(tmp.name).resolve()
        self.st=self.root/'state'
        self.goal='检查离线试验。'
        self.c=dict(project='p',task='t',goal=self.goal,sources={},read=[])
        self.p=dict(reason='milestone',next='review',questions=[],effects={},facts={})
        self.card=None
        self.n=0
    def source(self, readable=True, exists=True):
        self.c['sources']['x']=dict(path='hidden.txt',revision='v')
        if readable:self.c['read'].append('x')
        if exists:(self.root/'hidden.txt').write_bytes(b'secret')
    def call(self, mode,*opts, code=0, status=None, scripts=NEW, fault=None):
        c=self.root/'current'
        p=self.root/'packet'
        c.write_text(json.dumps(self.c),encoding='utf-8')
        p.write_text(json.dumps(self.p),encoding='utf-8')
        args=['--current',c,'--store',self.st,'--root',self.root]
        cli=scripts/'resume_card.py'
        if mode in ('checkpoint','full'):
            cli=scripts/'continuity.py'
            if mode=='checkpoint':
                args.extend(['--base',str(self.n),'--input',p])
            if self.n:args.extend(['--expected',str(self.n)])
            if mode=='full': mode='resume'
        else:
            args+=['--goal',self.goal,'--expected',str(self.n)]
            if mode in ('plan','save'):args+=['--input',p]
            if mode=='resume':args+=['--card',self.root/'card','--anchor',self.card['anchor']]
        previous=sig(self.st)
        cmd=[sys.executable,'-I','-X','utf8','-B','-S']
        if fault:
            cmd+=['-c',fault,str(scripts)]
        else:cmd+=[cli]
        r=subprocess.run([*cmd,mode,*args,*opts],stdin=subprocess.DEVNULL,capture_output=True,cwd=self.root,timeout=15)
        self.assertEqual(r.returncode,code,r.stderr[:200])
        if mode not in ('save','checkpoint') or (code and status!='saved_card_unavailable' and not fault):
            self.assertEqual(previous,sig(self.st))
        if code:
            self.assertFalse(r.stdout)
            self.assertNotIn(b'hidden',r.stderr)
            if status:
                self.assertEqual(json.loads(r.stderr)['status'],status)
                return json.loads(r.stderr)
            return
        self.assertFalse(r.stderr)
        out=json.loads(r.stdout)
        if mode in ('save','checkpoint'):self.n=out['generation']
        if mode in ('save','issue'):
            self.card=out
            (self.root/'card').write_bytes(r.stdout)
        return out
    def deny_write(self,reason,*opts):
        for mode in ['plan','save','checkpoint']:
            with self.subTest(mode=mode):self.call(mode,*opts,code=3,status=reason)
    def test_denied_scope_no_fingerprint(self):
        self.source(readable=False)
        # Error if any evidence is opened.
        fault='import sys;sys.path.insert(0,sys.argv.pop(1));import resume_card as m;m.journal.fingerprint=lambda *_:1/0;sys.exit(m.main())'
        r=self.call('plan',fault=fault)
        self.assertEqual([r['recommendation'],r['card'],r['writes'],r['cause']],['review_current','blocked',0,'outside_read_scope'])
        self.call('save',code=3,status='card_unavailable',fault=fault)
        self.assertFalse(self.st.exists())
    def test_missing_permitted_preflight(self):
        self.source(exists=False)
        self.assertEqual(self.call('plan')['cause'],'source_unavailable')
        self.call('save',code=3,status='card_unavailable')
        self.assertFalse(self.st.exists())
        (self.root/'hidden.txt').write_bytes(b'ok')
        self.assertEqual(self.call('save')['decision'],'read')
    def test_plain_save_when_missing_and_issue_only_after_restore(self):
        self.source(exists=False)
        self.call('checkpoint')
        self.call('issue',code=3,status='anchor_source_unavailable')
        (self.root/'hidden.txt').write_bytes(b'data')
        self.assertEqual(self.call('issue')['generation'],1)
        self.assertEqual(self.call('resume')['decision'],'read')
    def test_actual_postcommit_loss(self):
        self.source()
        fault="""import sys
sys.path.insert(0,sys.argv.pop(1))
import resume_card as m
from pathlib import Path
orig=m.journal.checkpoint
def after(*a,**kw):
    n=orig(*a,**kw)
    Path('hidden.txt').rename('removed')
    return n
m.journal.checkpoint=after
sys.exit(m.main())
"""
        failure=self.call('save',code=3,status='saved_card_unavailable',fault=fault)
        self.assertEqual(failure['generation'],1)
        self.call('save',code=3,status='generation_mismatch')
        self.n=1
        self.assertEqual(self.call('full')['status'],'verified')
        (self.root/'removed').rename(self.root/'hidden.txt')
        self.assertEqual(self.call('issue')['generation'],1)
        self.assertEqual(self.call('resume')['decision'],'read')
    def test_first_receipt_requires_named_intent(self):
        self.p.update(reason='after_effect',effects={'one':final()})
        self.deny_write('backfill_required')
        self.deny_write('backfill_required','--backfill','other')
        self.assertEqual(self.call('plan','--backfill','one')['recommendation'],'backfill')
        self.call('save','--backfill','one')
        self.assertEqual(self.call('resume')['effects'],{'one':'skip'})
        self.deny_write('unexpected_backfill','--backfill','one')
    def test_later_receipt_negative_requires_intent(self):
        self.call('save')
        self.p.update(reason='after_effect',effects={'one':final(state='not_executed')})
        self.deny_write('backfill_required')
        self.call('checkpoint','--backfill','one')
        self.assertEqual(self.call('full')['effects']['one'],'new_authorization_required')
    def test_backfill_wrong_phase(self):
        self.p.update(reason='complete',next=None,effects={'x':final()})
        self.deny_write('record_after_effect','--backfill','x')
    def test_no_batch_pending(self):
        self.p.update(reason='before_effect',effects={'a':WAIT,'b':WAIT})
        self.deny_write('one_effect_at_a_time')
    def test_no_batch_backfill(self):
        self.p.update(reason='after_effect',effects={'a':final(),'b':final('z')})
        self.deny_write('one_effect_at_a_time','--backfill','a')
    def test_new_pending_must_precede(self):
        self.p['effects']={'z':WAIT}
        self.deny_write('record_before_effect')
    def test_cannot_shortcut_resolution(self):
        self.p.update(reason='before_effect',effects={'a':WAIT})
        self.call('save')
        self.p.update(reason='complete',next=None,effects={'a':final()})
        self.deny_write('record_after_effect')
    def test_unresolved_no_new_even_with_backfill(self):
        self.p.update(reason='before_effect',effects={'a':WAIT})
        self.call('checkpoint')
        self.p.update(reason='after_effect',effects={'a':final(),'b':final('b')})
        self.deny_write('verify_prior_effect','--backfill','b')
    def test_no_mixing(self):
        self.p.update(reason='before_effect',effects={'a':WAIT,'b':final()})
        self.deny_write('one_effect_at_a_time','--backfill','b')
    def test_backfill_not_in_packet(self):
        self.p.update(reason='after_effect',effects={'one':final()},backfill='one')
        self.call('save',code=2)


    def test_unexpected_backfill_on_pending(self):
        self.p.update(reason='before_effect',effects={'one':WAIT})
        self.deny_write('unexpected_backfill','--backfill','one')
    def test_duplicate_backfill(self):
        self.p.update(reason='after_effect',effects={'one':final()})
        for mode in ['plan','save','checkpoint']:
            self.call(mode,'--backfill','one','--backfill','one',code=2)
    def test_extra_late_source_missing(self):
        self.call('save')
        self.source(exists=False)
        self.assertEqual(self.call('plan')['cause'],'source_unavailable')
        self.call('save',code=3,status='card_unavailable')
        self.assertEqual(self.call('full')['generation'],1)
    def test_prevent_receipt_overwrite(self):
        self.p.update(reason='after_effect',effects={'a':final()})
        self.call('checkpoint','--backfill','a')
        self.p['effects']['a']=final('other')
        self.call('checkpoint','--backfill','a',code=2)
        self.call('save','--backfill','a',code=2)
    def test_operation_during_pending_no_terminal_receipt(self):
        self.p.update(reason='before_effect',effects={'a':WAIT})
        self.call('save')
        self.p.update(reason='after_effect',effects={'a':{'status':'confirmed'}})
        self.call('save',code=2)
        self.assertEqual(self.call('resume')['effects'],{'a':'verify_only'})
    def test_destination_check_rejects_extras(self):
        import shutil
        target=self.root/'.agents'/'skills'/'agent-context-planner'
        shutil.copytree(NEW.parent,target)
        def check():
            return subprocess.run([sys.executable,'-I','-B','-S',NEW/'install.py','--project',self.root,'--check'],
                                  capture_output=True,timeout=15)
        self.assertTrue(check().stdout.startswith(b'VERIFIED 31 '))
        (target/'scripts/extra').write_bytes(b'synthetic')
        before=sig(target)
        self.assertEqual(check().returncode,2)
        self.assertEqual(before,sig(target))
    def test_package_guide_matches_manifest(self):
        import runpy
        expected=runpy.run_path(str(NEW/'install.py'))['FILES']
        self.assertEqual(len(expected),31)
        self.assertEqual(sorted(expected),sorted(p.relative_to(NEW.parent).as_posix() for p in NEW.parent.rglob('*') if p.is_file()))
        for lang in ('install.md','install.zh-CN.md'):
            self.assertIn('VERIFIED '+str(len(expected)),(NEW.parent/'references'/lang).read_text(encoding='utf-8'))
        self.assertIn('allow_implicit_invocation: false',(NEW.parent/'agents/openai.yaml').read_text(encoding='utf-8'))


    def test_worker_dies_before_card_output(self):
        fault="""import sys,os
sys.path.insert(0,sys.argv.pop(1))
import resume_card as m
def lost(card):
    assert card['generation']==1
    os._exit(75)
m.emit=lost
sys.exit(m.main())
"""
        self.p.update(reason='before_effect',effects={'job':WAIT})
        self.call('save',code=75,fault=fault)
        self.assertFalse((self.root/'card').exists())
        self.call('save',code=3,status='generation_mismatch')
        self.n=1
        self.assertEqual(self.call('full')['effects'],{'job':'verify_only'})
        self.assertEqual(self.call('issue')['decision'],'verify_only')
        self.assertEqual(self.call('resume')['effects'],{'job':'verify_only'})
    def test_receipt_readback_error_after_commit(self):
        fault="""import sys
sys.path.insert(0,sys.argv.pop(1))
import resume_card as m
verify=m.journal._verify_record
def fail(path,expected):
    if '.receipts' in path.parts:
        assert path.exists()
        raise m.journal.StateConflict('checksum_mismatch')
    verify(path,expected)
m.journal._verify_record=fail
sys.exit(m.main())
"""
        self.call('save',code=3,status='checksum_mismatch',fault=fault)
        self.assertFalse((self.root/'card').exists())
        self.n=1
        self.assertEqual(self.call('full')['status'],'verified')
        self.assertEqual(self.call('issue')['decision'],'recheck')
    def test_no_shorthand_backfill(self):
        self.p.update(reason='after_effect',effects={'one':final()})
        for mode in ('plan','save','checkpoint'):
            self.call(mode,'--back','one',code=2)
    def test_resolved_pending_id_cannot_be_used_for_new_attempt(self):
        self.p.update(reason='before_effect',effects={'one':WAIT})
        self.call('save')
        self.p.update(reason='after_effect',effects={'one':final('cancel','not_executed')})
        self.call('save')
        self.assertEqual(self.call('resume')['effects']['one'],'new_authorization_required')
        self.p.update(reason='before_effect',effects={'one':WAIT})
        self.call('save',code=2)
        self.call('checkpoint',code=2)
    def test_unknown_persists_during_pause(self):
        self.p.update(reason='before_effect',effects={'a':WAIT})
        first=self.call('save')
        self.p['reason']='quota'
        self.assertEqual(self.call('plan')['recommendation'],'reuse')
        self.assertEqual(first,self.call('save'))
        self.p.update(reason='complete',next=None)
        self.deny_write('unfinished')
    def test_cancel_backfill_not_a_new_authorization(self):
        self.p.update(reason='after_effect',effects={'prior':final('audit1','not_executed')})
        self.call('save','--backfill','prior')
        self.assertEqual(self.call('resume')['decision'],'review')
        self.assertEqual(self.call('resume')['effects']['prior'],'new_authorization_required')
        self.call('resume','--fact','x',code=3,status='fact_unavailable')

if __name__=='__main__':unittest.main(verbosity=2)
