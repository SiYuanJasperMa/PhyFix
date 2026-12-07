"""Schema + evidence provenance checks. Does not decide physical correctness."""
from pathlib import Path
import argparse, hashlib, json
import jsonschema

ROOT=Path(__file__).resolve().parents[1]
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def records(p):return [json.loads(s) for s in Path(p).read_text(encoding='utf-8').splitlines() if s.strip()]
def require(value,message):
    if not value:raise ValueError(message)
def native(e):
    ids=e['native_frame_indices']
    return e.get('coverage_kind')=='consecutive_native' and len(ids)>=2 and all(b==a+1 for a,b in zip(ids,ids[1:]))

def validate(r, ledger, evidence_root=None, formal=False, source_contract_file=None):
    jsonschema.Draft202012Validator(json.loads((ROOT/'schemas/result.schema.json').read_text())).validate(r)
    require(len({q['criterion_id'] for q in r['criteria']})==len(r['criteria']),'duplicate criterion')
    if source_contract_file:
        p=Path(source_contract_file);require(sha(p)==r['source_contract_sha256'],'source contract hash mismatch')
        c=json.loads(p.read_text(encoding='utf-8'))
        require(c['case_id']==r['case_id'] and c['source_sha256']==r['media']['source_sha256'],'contract source mismatch')
        original={q['criterion_id']:q for q in c['criteria']}
        require(set(original)=={q['criterion_id'] for q in r['criteria']},'criterion denominator changed')
        for q in r['criteria']:
            require(all(q[k]==original[q['criterion_id']][k] for k in ['domain','source_validity']),'criterion source validity/domain changed')
    else:
        require(not formal,'formal review requires frozen per-case source contract file')
        original=None
    def refs(ids, role=None):
        require(ids,'missing evidence')
        es=[]
        for eid in ids:
            require(eid in ledger,'unknown evidence '+eid);e=ledger[eid]
            require(e['case']==r['case_id'],'wrong evidence case')
            expected=r['media']['source_sha256'] if e['clip']=='source' else r['media']['output_sha256']
            require(e['video_sha256']==expected,'wrong evidence media SHA')
            require(e['clip']=='source' or e['clip']==r['output_alias'],'other candidate evidence')
            if role: require((e['clip']=='source')==(role=='source'),'wrong evidence role')
            ids_=e['native_frame_indices'];pts=e['native_pts_seconds']
            require(len(ids_)==len(pts)>0,'bad PTS/index lengths')
            require(all(b>a for a,b in zip(ids_,ids_[1:])) and all(b>a for a,b in zip(pts,pts[1:])),'nonmonotonic frames/PTS')
            roi=e.get('crop_xyxy')
            if roi:
                w,h=e['native_dimensions'];x0,y0,x1,y1=roi
                require(0<=x0<x1<=w and 0<=y0<y1<=h,'ROI outside native frame')
            if evidence_root:
                root=Path(evidence_root).resolve();p=(root/e['path']).resolve()
                require(p.is_relative_to(root),'evidence path escaped root')
                require(p.is_file() and sha(p)==e['sha256'],'missing or modified evidence image')
            es.append(e)
        return es
    inspected=refs(r['inspection']['evidence_ids'])
    for role in ['source','output']:
        role_evidence=[e for e in inspected if (e['clip']=='source')==(role=='source')]
        require(any(e.get('operation')=='overview' for e in role_evidence),'overview required for both clips')
        require(any(native(e) for e in role_evidence),'central native evidence required for both clips, including uncertain judgments')
    require(set(e for q in r['criteria'] for k in ['source_evidence_ids','output_evidence_ids'] for e in q[k]).issubset(set(r['inspection']['evidence_ids'])),'criterion cites unseen evidence')
    for q in r['criteria']:
        ss=refs(q['source_evidence_ids'],'source');oo=refs(q['output_evidence_ids'],'output')
        if q['degree']!='unassessable':
            require(q['source_validity'] not in ['unverified','contradicted'],'unverified source physics cannot receive repair verdict')
            if original is None or original[q['criterion_id']]['native_required']:
                require(any(native(e) for e in ss) and any(native(e) for e in oo),'native evidence required for both clips')
        if q['claim_scope']=='continuous_interval':
            interval=q['output_interval_s'];require(interval and 0<=interval[0]<interval[1],'missing continuous claim interval')
            eligible=[e for e in oo if e.get('continuous_interval_certified') and e.get('certified_interval_s') and e['certified_interval_s'][0]<=interval[0] and e['certified_interval_s'][1]>=interval[1]]
            require(eligible,'sparse/unverified evidence cannot certify continuous absence')
            expected=set(eligible[0].get('request_native_frame_indices',[]))
            seen=set(i for e in eligible for i in e['native_frame_indices'])
            require(expected and expected.issubset(seen),'incomplete native pages for continuous claim')
    refs(r['target_event']['evidence_ids']);refs(r['positive_task_change']['evidence_ids']);refs(r['new_defects']['evidence_ids'])
    if r['target_event']['status']=='removed':
        require(r['positive_task_change']['status']!='yes' and not any(q['degree'] in ['resolved','materially_improved'] for q in r['criteria']),'event deletion cannot earn repair credit')
    if formal:
        require(r['run_mode']=='formal','development record cannot become formal by aggregation')
        rv=r['reviewer'];require(rv['requested_model'] and rv['provider_response_model'] and rv['request_ids'],'formal provider identity/request IDs missing')
        require(not r['exposure']['prior_case_exposure'] and not r['exposure']['prior_method_exposure'],'worker has prior exposure')
        require(r['exposure']['generator_identity_masked'] and r['exposure']['independent_blinding_claim'],'formal worker masking not established')
        require(r['usage']['input_tokens'] is not None and r['usage']['output_tokens'] is not None,'formal usage not recorded')
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--reviews',type=Path,required=True);p.add_argument('--ledger',type=Path,required=True);p.add_argument('--evidence-root',type=Path);p.add_argument('--formal',action='store_true');p.add_argument('--contracts-dir',type=Path);a=p.parse_args()
    es=records(a.ledger);require(len({e['evidence_id'] for e in es})==len(es),'duplicate evidence ID');ledger={e['evidence_id']:e for e in es}
    rs=records(a.reviews);require(len({r['job_id'] for r in rs})==len(rs),'duplicate job ID')
    for r in rs:validate(r,ledger,a.evidence_root,a.formal,(a.contracts_dir/(r['case_id']+'.json')) if a.contracts_dir else None)
    print(json.dumps({'validated_records':len(rs),'evidence_records':len(es),'mode':'formal' if a.formal else 'development_provenance_only','physical_correctness_validated':False}))
if __name__=='__main__':main()
