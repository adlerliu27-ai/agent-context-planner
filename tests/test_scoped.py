"""A scoped result certifies one note, never unrelated materials."""
import json
import unittest
from unittest.mock import patch
from labs.source_review import cards, notebook, save, measure


class Scoped(unittest.TestCase):
    def setUp(self):
        case=notebook(5)
        self.common,self.extra,self.live=case.__enter__()
        self.addCleanup(case.__exit__,None,None,None)
        self.called=[]
        self.kw={**self.common,**self.extra}
        self.root=self.kw['root']

    def invoke(self,**kw):
        return cards.resume_scoped(**{**self.kw, **kw})

    def deny(self,reason=None,**kwargs):
        result=self.invoke(**kwargs)
        self.assertEqual(set(result),{'status','stage','reason'})
        self.assertEqual(result['status'],'blocked')
        if reason:self.assertEqual(result['reason'],reason)

    def repin(self):
        self.kw['dependency_pin']=cards.scope_pin(anchor=self.kw['anchor'],bindings=self.kw['bindings'],
                                                 requires=self.kw['requires'])

    def test_omitted_unrelated_changes(self):
        (self.root/'item4.txt').unlink()
        self.live.pop('source4')
        self.assertEqual(cards.resume_checked(**self.common)['status'],'blocked')
        def reader(ids):
            self.called.append(ids)
            return self.common['read_sources'](ids)
        with patch.object(cards.journal,'fingerprint',wraps=cards.journal.fingerprint) as fp:
            result=self.invoke(read_sources=reader)
            self.assertEqual(result['decision'],'fact_only')
            self.assertEqual(result['excluded'],2)
            self.assertEqual(result['selected']['note'],'Observation 0')
            self.assertEqual([c.args[1] for c in fp.call_args_list],['item0.txt','item1.txt','item2.txt']*2)
        self.assertEqual(self.called,[('source0','source1','source2')]*2)

    def test_transitive_revoke(self):
        self.live.pop('source2')
        with patch.object(cards.journal,'fingerprint') as f:
            self.deny('check_source')
            f.assert_not_called()

    def test_transitive_revision(self):
        self.live['source2']=('new',self.live['source2'][1])
        self.deny('refresh_evidence')

    def test_transitive_file_drift(self):
        (self.root/'item2.txt').write_bytes(b'new')
        self.deny('refresh_evidence')

    def test_incomplete_graph(self):
        del self.kw['requires']['item0']
        self.deny('check_scope')

    def test_graph_weakening(self):
        self.kw['requires']['item1']=[]
        self.deny('check_scope')

    def test_disconnected_cycle(self):
        self.kw['requires']['item4']=['item4']
        with self.assertRaises(ValueError):self.repin()
        self.deny('check_scope')

    def test_missing_or_duplicate_edge(self):
        for bad in (['missing'],['item1','item1'],'item1'):
            self.kw['requires']['item0']=bad
            self.deny('check_scope')

    def test_same_external_dep_is_deduplicated(self):
        self.kw['bindings']['item1']['dependencies']=self.kw['bindings']['item2']['dependencies']
        self.kw['requires']['item0'].append('item2')
        self.repin()
        def reader(ids):
            self.called.append(ids)
            return self.common['read_sources'](ids)
        self.assertEqual(self.invoke(read_sources=reader)['checked'],3)
        self.assertEqual(self.called,[('source0','source2')]*2)

    def test_excluded_binding_is_pinned(self):
        self.kw['bindings']['item4']['sha256']='f'*64
        self.deny('check_scope')
        self.repin()
        self.deny('full_review')

    def test_excluded_permission_change(self):
        scope=cards.journal.read_doc(self.kw['current'])
        scope['read'].remove('item4')
        save(self.kw['current'],scope)
        self.deny('check_scope')

    def test_goal_generation_and_receipt(self):
        self.deny('check_scope',goal='edited')
        self.deny('check_state',expected=2)
        self.deny('check_scope',expected=True)
        rec=self.kw['store']/'.receipts/example/review/00000001.json'
        rec.write_bytes(b'{}')
        self.deny('check_state')

    def test_bad_card_does_not_open_sources(self):
        self.kw['card'].write_bytes(b'{}')
        with patch.object(cards.journal,'fingerprint') as fp:
            self.deny('check_state',read_sources=lambda ids:self.called.append(ids))
            fp.assert_not_called()
        self.assertEqual(self.called,[])

    def test_card_pin_and_scope_pin(self):
        self.deny('check_scope',dependency_pin='9'*64)
        self.kw['anchor']='e'*64
        self.repin()
        self.deny('check_state')

    def test_late_scope_change(self):
        def reader(ids):
            self.called.append(ids)
            if len(self.called)==2:save(self.kw['current'],{})
            return self.common['read_sources'](ids)
        self.deny('check_scope',read_sources=reader)

    def test_late_change_to_fact(self):
        def reader(ids):
            self.called.append(ids)
            if len(self.called)==2:(self.root/'item1.txt').write_bytes(b'changed')
            return self.common['read_sources'](ids)
        self.deny('refresh_evidence',read_sources=reader)
        self.assertEqual(len(self.called),2)

    def test_no_exception_details_or_unexpected_ids(self):
        def fail(ids):raise PermissionError('hidden')
        self.deny('check_access',read_sources=fail)
        self.deny('check_source',read_sources=lambda ids:self.live)
        self.deny('check_source',read_sources=lambda ids:1/0)

    def test_pending_blocks_even_independent_facts(self):
        envelope=cards.journal.read_doc(self.kw['store']/'example/review/checkpoints/00000001.json')
        p={k:v for k,v in envelope['snapshot'].items() if k in cards.journal.EXTRA}
        p.update(reason='before_effect',effects={'publish':{'status':'pending'}})
        scope=cards.journal.read_doc(self.kw['current'])
        cards.journal.checkpoint(self.kw['store'],self.root,scope,p,1,expected=1)
        args=cards.argparse.Namespace(**self.kw)
        card=cards.view(args,scope,2)
        save(self.kw['card'],card)
        self.kw.update(expected=2,anchor=card['anchor'])
        self.repin()
        self.deny('check_receipts',read_sources=lambda ids:self.called.append(ids))
        self.assertFalse(self.called)

    def test_read_limits(self):
        row=measure(100)
        self.assertEqual(row['full']['file_reads'],200)
        self.assertEqual(row['scoped']['file_reads'],6)
