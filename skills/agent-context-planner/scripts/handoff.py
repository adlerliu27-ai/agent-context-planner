"""Explicit local resumption. Only repair --apply may create one missing card."""
from collections import Counter
import json
import os
import stat
import sys
from pathlib import Path

if sys.version_info < (3, 12):
    raise SystemExit("Python 3.12+ required")

sys.path.insert(0,str(Path(__file__).resolve().parent))
import continuity as journal
import workflow as wf
import workflow_graph as graph
from save_advice import advice
from card_recovery import recover

check=wf.check
CAP=2048


def report(decision, reason, **fields):
    return dict(decision=decision,reason=reason,execute=False,writes=0,**fields)


def difference(left,right):
    """One minimal enclosing mismatch interval. No string fragments, normalization or case folding."""
    start=0
    while start<min(len(left),len(right)) and left[start]==right[start]:
        start+=1
    a,b=len(left),len(right)
    while min(a,b)>start and left[a-1]==right[b-1]:
        a-=1
        b-=1
    return dict(start=start,previous_end=a,current_end=b,
                previous_length=len(left),current_length=len(right))


def digest_intent(pin,generation,anchor):
    # A prospective comparison value, never a claim that a write took place.
    return journal._digest(['acp-intent-1',pin,generation,anchor])


def scope_of(snapshot):
    return {k:snapshot[k] for k in journal.CURRENT}


def original_anchor(snapshot,receipt):
    current=scope_of(snapshot)
    check(snapshot['sources'].keys()==snapshot['facts'].keys()==set(snapshot['read']),
          'incomplete_scope')
    hashes={k:v['sha256'] for k,v in snapshot['facts'].items()}
    return journal._digest(['reorient-1',receipt,current,list(current['sources']),hashes])


def future_intent(pin,current,packet,n,prior_receipt):
    snapshot={**current,**packet}
    envelope={'generation':n,'checksum':journal._digest([n,snapshot])}
    receipt=journal._digest(journal._receipt(current,envelope,prior_receipt))
    return digest_intent(pin,n,original_anchor(snapshot,receipt))


def _single_history_file(path):
    # Windows DirEntry.stat() can report zero links for a normal file.
    # Query the actual path on each pass, without trusting cached entry metadata.
    attrs = os.stat(path, follow_symlinks=False)
    check(stat.S_ISREG(attrs.st_mode) and attrs.st_nlink == 1 and
          not (getattr(attrs, 'st_file_attributes', 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT),
          'history_alias')


def guard_history(folder,receipts):
    """Reject incomplete publications and unexpected aliases. Leave recovery to the owner."""
    for parent in (folder, receipts, folder.parent):
        with os.scandir(parent) as children:
            for item in children:
                key=item.name.casefold()
                check(not key.startswith('.pending-'),'publication_residue')
                if key.endswith('.json') or key=='.receipt-mode':
                    _single_history_file(item.path)
    marker=journal._no_link(folder.parents[2]/'.adoption')
    if marker.exists():
        _single_history_file(marker)


def read_head(store,current,expected):
    folder=journal._directory(store,current)
    receipts=journal._receipt_dir(store,current)
    with journal._task_lock(folder,writing=False) as locked:
        guard_history(folder,receipts)
        state=journal._head(folder,receipts,current,expected)
        if not locked:
            check(journal._head(folder,receipts,current,expected)==state,'state_changed')
        guard_history(folder,receipts)
    check(state[1] and state[2],'unverified_state')
    return state


def grant(old,current):
    check(old['sources'].keys()==current['sources'].keys()==set(current['read']),'read_scope_changed')
    for key,item in current['sources'].items():
        check(item['path']==old['sources'][key]['path'],'path_changed')
    import unicodedata
    names=[unicodedata.normalize('NFC',row['path']).casefold() for row in current['sources'].values()]
    check(len(names)==len(set(names)),'path_alias')


def select_inputs(args):
    root=journal._checked_base(args.bundle)
    check(root.is_dir(),'bundle')
    paths=dict(review='review.json',export='export.json',current='current.json',
               store='state',root='files',cards='.')
    data={}
    pin=args.pin
    if args.layout:
        layout=root/'layout.json'
        data[layout]=wf.raw(layout,4096)
        check(wf.digest(data[layout])==args.pin,'layout_pin')
        doc=wf.decode(data[layout])
        check(set(doc)==set(paths)|{'schema','review_pin'} and doc['schema']=='acp-layout-1','layout')
        pin=doc['review_pin']
        paths={key:doc[key] for key in paths}
    for key,rel in paths.items():
        parts=() if key=='cards' and rel=='.' else journal._relative_parts(rel)
        setattr(args,key,journal._checked_base(root.joinpath(*parts)))
    check(args.cards.is_dir(),'card_directory')
    data[args.review]=wf.raw(args.review)
    review=wf.approval(data[args.review],pin,wf.decode(data[args.review]))
    for path in (args.current,args.export):
        data[path]=wf.raw(path)
    cur=wf.decode(data[args.current])
    journal.validate(cur)
    check(wf.identity(cur)==wf.identity(review),'current_task')
    task,_=wf.select(wf.decode(data[args.export]),review['project'],review['task'])
    changes=graph.diff(review['requires'],wf.proposed(task))
    live={'current':cur['goal'],'export':task['goal']}
    if args.goal_stdin:
        raw=sys.stdin.buffer.read(2049)
        check(0<len(raw)<=2048,'goal_required')
        live['request']=raw.decode('utf8').removesuffix('\n').removesuffix('\r')
        journal.text(live['request'])
    differences={k:difference(review['goal'],g) for k,g in live.items() if g!=review['goal']}
    return data,review,cur,task,changes,differences


class Session:
    def __init__(self,args,data,review,cur,task,changes):
        self.a,self.data,self.current,self.task,self.changes=args,data,cur,task,changes
        self.base=review
        self.n=review['generation']+int(args.intent is not None)
        self.state=read_head(args.store,cur,self.n)
        _,self.old,receipt=self.state
        actual=original_anchor(self.old,receipt)
        if args.intent is None:
            check(actual==review['anchor'],'anchor_mismatch')
        else:
            # The caller must bring the pre-commit intent separately. Never derive a
            # new expectation from the recovered state after a missing response.
            check(digest_intent(args.pin,self.n,actual)==args.intent,'unconfirmed_intent')
        self.review=dict(review,generation=self.n,anchor=actual)
        check(wf.identity(self.old)==wf.identity(review) and self.old['goal']==review['goal'],'state_scope')
        check(self.old['sources'].keys()==review['requires'].keys(),'unreviewed_sources')
        grant(self.old,cur)
        check(journal._checked_base(args.root).is_dir(),'root')
        args.card=self.locate_card()
        self.present=journal._checked_base(args.card).exists()
        self.stop=None
        if self.present:
            self.data[args.card]=wf.raw(args.card,4096)
            _,_,self.stop=wf._status_from_head(task,self.review,cur,wf.decode(self.data[args.card]),
                                               self.old,actual)
        rows=self.old['effects']
        uses=Counter(row['receipt'] for row in rows.values() if 'receipt' in row)
        self.duplicates={k for k,row in rows.items() if uses[row.get('receipt')]>1}
        status={k:('pending' if k in self.duplicates else row['status']) for k,row in rows.items()}
        self.counts={k:sum(value==v for value in status.values()) for k,v in
                     [('skip','confirmed'),('verify_only','pending'),('new_authorization_required','not_executed')]}
        self.info=dict(project=cur['project'],task=cur['task'],generation=self.n,effects=self.counts)
        waiting=sorted(k for k,v in status.items() if v=='pending')
        if waiting:self.info['first_unverified']=waiting[0]
        self.confirm(full=False)

    def locate_card(self):
        # Use one deterministic slot even after losing a publication response.
        check(not any(p.name.casefold().startswith('.card-') and p.name.casefold().endswith('.tmp')
                      for p in journal._checked_base(self.a.cards).iterdir()),'card_residue')
        plain=journal._checked_base(self.a.cards/'card.json')
        numbered=journal._checked_base(self.a.cards/('card-%d.json'%self.n))
        if plain.exists():
            raw=wf.raw(plain,4096)
            item=wf.decode(raw)
            check(type(item.get('generation')) is int and 0<item['generation']<=self.n and
                  all(item.get(k)==self.review[k] for k in ('project','task')),'card_conflict')
            if item['generation']==self.n:
                check(not numbered.exists(),'ambiguous_cards')
                return plain
            # A historical slot stays untouched. Only the verified current card is used.
            prior=item['generation']
            name='%08d.json'%prior
            raw_state=journal._directory(self.a.store,self.current)/name
            old=journal._snapshot(raw_state,self.current,prior)[1]['snapshot']
            record=wf.decode(wf.raw(journal._receipt_dir(self.a.store,self.current)/name))
            check(item.get('schema')=='acp-card-1' and
                  item.get('anchor')==original_anchor(old,journal._digest(record)) and
                  item.get('prompt')==wf.cards.draft_text(item),'card_conflict')
            if plain in self.data:
                check(self.data[plain]==raw,'input_changed')
            self.data[plain]=raw
            return numbered
        return numbered if numbered.exists() else plain

    def confirm(self,full=True):
        for path,expected in self.data.items():
            check(wf.raw(path)==expected,'input_changed')
        check(self.locate_card()==self.a.card,'card_slot_changed')
        if not full:
            return
        now=read_head(self.a.store,self.current,self.n)
        check(now==self.state and original_anchor(now[1],now[2])==self.review['anchor'],'state_changed')
        # A long final chain check must not hide a concurrent grant or card change.
        self.confirm(full=False)

    def observed(self,keys):
        issues={}
        # Revalidate grants around both observations. The journal is read in
        # full before and after, without persistent caches or trusted mtimes.
        def identity(path):
            st=journal._checked_base(path).stat()
            return (st.st_dev,st.st_ino,st.st_nlink,st.st_size,st.st_ctime_ns,st.st_mtime_ns)

        inputs={p:identity(p) for p in self.data}
        def check_inputs():
            check(all(identity(p)==saved for p,saved in inputs.items()),'input_changed')

        # Metadata is used only to detect extra changes. It never replaces a digest.
        evidence={}
        for pass_index in range(2):
            self.confirm(full=False)
            for k in sorted(keys):
                check_inputs()
                source=self.current['sources'][k]
                if source['revision']!=self.old['sources'][k]['revision']:
                    issues[k]='revision'
                    continue
                path=self.a.root/source['path']
                try:
                    value=identity(path)
                    check(value==evidence.setdefault(k,value),'source_changed')
                except (ValueError,OSError):
                    issues[k]='unavailable'
                    continue
                for item,reason in wf.observe(self.a.root,self.current,self.old,{k}).items():
                    issues.setdefault(item,reason)
            self.confirm(full=pass_index==1)
        for k,value in evidence.items():
            check_inputs()
            try:
                if identity(self.a.root/self.current['sources'][k]['path'])!=value:
                    issues[k]='changed'
            except (ValueError,OSError):
                issues[k]='unavailable'
        check_inputs()
        return issues

    def output(self,decision,reason,**kw):
        return report(decision,reason,**self.info,**kw)

    def receipt_conflict(self,proof=None):
        for op,rid in self.task.get('receipts',{}).items():
            item=self.old['effects'].get(op)
            if not item or (proof or {}).get(op,item).get('receipt')!=rid:
                return True
        return False

    def repair(self):
        a=self.a
        check(not self.changes['impacted'],'dependency_review')
        # If a pending operation now has an exported receipt, require matching
        # independent observations. The regenerated card must still say verify_only.
        observed=self.proof()
        if observed is not None:
            journal.validate(dict(self.old,effects=observed),saved=True)
            pending={k for k in self.task.get('receipts',{})
                     if self.old['effects'].get(k,{}).get('status')=='pending'}
            check(observed.keys()==pending,'receipt_scope')
            rows={**self.old['effects'],**observed}
            ids=[v['receipt'] for v in rows.values() if 'receipt' in v]
            check(len(ids)==len(set(ids)),'receipt_already_used')
        check(not self.receipt_conflict(observed),'receipt_disagreement')
        check(scope_of(self.old)==self.current and list(self.old['sources'])==list(self.current['sources']),
              'scope_changed')
        out=recover(root=a.root,store=a.store,current=a.current,card=a.card,expected=self.n,
                    anchor=self.review['anchor'],goal=self.review['goal'],apply=a.apply,
                    validate=self.confirm,approved_current=self.data[a.current])
        # Preserve an explicit partial-write indication if the post-publication read failed.
        return dict(self.info,**out,execute=False)

    def resume(self):
        if self.stop:
            return self.output(self.stop['decision'],self.stop['reason'])
        key=self.a.fact
        approved=self.review['requires']
        selected=wf.closure(approved,key)
        dirty=set(self.changes['impacted'])
        keys=selected-dirty
        bad=self.observed(keys)
        dirty.update(graph.affected(approved,set(bad)))
        counts=dict(scope='fact' if key else 'task',checked=len(keys),
                    excluded=len(approved)-len(selected),affected=len(dirty & selected if key else dirty))
        if counts['affected']:
            causes=set(bad)
            for category in ('changed','unknown','removed','added'):
                causes.update(self.changes[category])
            return self.output('review','refresh_evidence',first_review=next(iter(sorted(causes & selected if key else causes)),None),
                               **counts)
        complete=self.old['reason']=='complete' and not key
        if key:counts['fact']=key
        if self.a.include_note:
            # Only one specifically requested, fully checked local fact. Never run its text.
            counts['untrusted_note']=self.old['facts'][key]['note']
        return self.output('complete' if complete else 'ready','verified_scope',**counts)

    def proof(self):
        if self.a.proof is None:return None
        raw=wf.raw(self.a.proof)
        check(wf.digest(raw)==self.a.proof_pin,'receipt_pin')
        check(self.a.proof not in self.data,'input_alias')
        self.data[self.a.proof]=raw
        doc=wf.decode(raw)
        check(set(doc)=={'schema','project','task','generation','anchor','effects'} and
              doc['schema']=='acp-observations-1' and type(doc['generation']) is int and
              all(doc[k]==self.review[k] for k in ('project','task','generation','anchor')) and
              type(doc['effects']) is dict and doc['effects'],'receipt_scope')
        return doc['effects']

    def advise(self):
        a=self.a
        packet=None
        if a.packet is not None:
            check(a.packet not in self.data,'input_alias')
            self.data[a.packet]=wf.raw(a.packet)
            packet=wf.decode(self.data[a.packet])
        proof=self.proof()
        choice=advice(self.old,self.current,packet,proof)
        kind=choice['recommendation']
        self.confirm()
        if kind=='verify_only' or self.receipt_conflict(proof if kind=='after_effect' else None):
            return self.output('verify_only',choice['reason'] if kind=='verify_only' else 'receipt_disagreement',
                               recommendation='verify_only')
        if kind=='review':
            return self.output('review',choice['reason'],recommendation=kind,diff=choice['diff'])
        if self.changes['impacted']:
            return self.output('review','dependency_review',recommendation='review')
        bad=self.observed(set(self.old['sources']))
        if bad:
            return self.output('review','refresh_evidence',recommendation='review',first_review=sorted(bad)[0])
        extra={}
        if kind!='reuse':
            check(kind in ('checkpoint','before_effect','after_effect') and packet,'bad_recommendation')
            # Changed contents invalidate previous downstream conclusions. Require independent
            # refresh through the original workflow before issuing any new commitment.
            check(packet['facts'].keys()==self.old['facts'].keys() and
                  all(row['sha256']==self.old['facts'][k]['sha256'] for k,row in packet['facts'].items()),
                  'evidence_mismatch')
            extra.update(expected_if_committed=self.n+1,
                         intent=future_intent(a.pin,self.current,packet,self.n+1,self.state[2]))
        return self.output('advisory',choice['reason'],recommendation=kind,diff=choice['diff'],**extra)


def run(a):
    data,review,cur,task,changes,delta=select_inputs(a)
    if delta:
        return report('review','goal_changed',goal_diff=delta)
    session=Session(a,data,review,cur,task,changes)
    if session.duplicates:
        return session.output('verify_only','receipt_already_used')
    if a.command=='repair':return session.repair()
    if not session.present:
        if session.counts['verify_only']:
            return session.output('verify_only','check_receipts_and_missing_card')
        return session.output('review','check_missing_card')
    if a.command=='advise':return session.advise()
    return session.resume()


def parse(argv):
    parser=wf.SafeParser(description=__doc__,allow_abbrev=False)
    sub=parser.add_subparsers(required=True,dest='command')
    for name in ('resume','advise','repair'):
        p=sub.add_parser(name,allow_abbrev=False)
        p.add_argument('--bundle',type=Path,default=Path.cwd())
        p.add_argument('--pin',required=True,help='Independently retained review or layout digest')
        p.add_argument('--goal-stdin',action='store_true')
        p.add_argument('--layout',action='store_true',help='Pin a local layout.json with a nested review digest')
        p.add_argument('--intent',help='Independently retained pre-commit intent for exactly N+1')
        if name=='resume':
            p.add_argument('--fact')
            p.add_argument('--include-note',action='store_true')
        if name=='advise':
            p.add_argument('--packet',type=Path)
        if name in ('advise','repair'):
            p.add_argument('--proof',type=Path)
            p.add_argument('--proof-pin')
        if name=='repair':p.add_argument('--apply',action='store_true')
    opts=[v.split('=',1)[0] for v in argv if v.startswith('--')]
    check(len(set(opts))==len(opts),'duplicate_argument')
    args=parser.parse_args(argv)
    if getattr(args,'include_note',False):check(args.fact,'require_fact')
    if args.command in ('advise','repair'):
        check((args.proof is None)==(args.proof_pin is None),'require_proof_pair')
    if args.command=='advise':
        check(args.intent is None,'renew_review_for_new_advice')
    return args


def next_check(reply):
    if reply['writes'] and reply['decision']=='blocked':
        return 'inspect_existing_card_no_retry'
    if reply.get('effects',{}).get('verify_only') and reply.get('recommendation')!='after_effect':
        return 'check_receipts_no_retry'
    why=reply['reason']
    if why=='check_missing_card':return 'preview_same_generation_repair'
    if why=='goal_changed':return 'confirm_current_goal'
    if why in ('refresh_evidence','dependency_review'):return 'review_sources'
    return {
        'verify_only':'check_receipts_no_retry','ready':'continue_verified_scope',
        'complete':'skip_completed_task','would_reissue':'confirm_card_only_authorization',
        'already_present':'resume_read_only','reissued':'resume_read_only',
        'reuse':'keep_checkpoint','checkpoint':'retain_intent_before_authorized_save',
        'before_effect':'retain_intent_before_authorized_save',
        'after_effect':'record_verified_outcome_only',
    }.get(reply.get('recommendation',reply['decision']),'review_before_continuing')


def main(argv):
    try:
        reply=run(parse(argv))
    except wf.Pause as exc:
        reply=report('blocked',exc.reason)
    except journal.StateConflict:
        reply=report('blocked','verify_generation_and_receipts')
    except (OSError,ValueError,KeyError,TypeError,OverflowError,RecursionError):
        reply=report('blocked','invalid_or_unavailable')
    reply['next_check']=next_check(reply)
    raw=(json.dumps(reply,ensure_ascii=False,separators=(',',':'),sort_keys=True)+'\n').encode('utf8')
    if len(raw)>CAP:
        reply=report('blocked','full_review_required')
        raw=(json.dumps(reply)+'\n').encode()
    sys.stdout.buffer.write(raw)
    return 0 if reply['decision'] in ('ready','complete','advisory','would_reissue',
                                      'already_present','reissued') else 3

if __name__=='__main__':sys.exit(main(sys.argv[1:]))
