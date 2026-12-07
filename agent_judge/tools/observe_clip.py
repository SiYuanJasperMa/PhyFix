"""Coordinator-side, CPU-only evidence extractor. Expose alias/operation arguments, not shell access, to an agent.

Manifest (coordinator-private): {allowed_media_root, clips: {alias: {path, sha256, case, clip, role}}}.
All decoding is streaming; retained RGB memory is at most one 16-frame display page.
No interpolation, model inference, network, private-key access, or automatic verdicts.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse,bisect,hashlib,json,math,re
import av
from PIL import Image,ImageDraw

VERSION='observe_clip_v0.1'
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for b in iter(lambda:f.read(1024*1024),b''):h.update(b)
    return h.hexdigest()
def timeline(p):
    values=[];dims=None
    with av.open(str(p)) as c:
        s=c.streams.video[0];s.codec_context.thread_count=1
        for i,f in enumerate(c.decode(s)):
            if f.pts is None or f.time_base is None:raise ValueError('native PTS unavailable')
            values.append(float(f.pts*f.time_base));dims=[f.width,f.height]
    if not values or any(b<=a for a,b in zip(values,values[1:])):raise ValueError('empty or nonmonotonic native PTS')
    return values,dims
def select_pts(pts,operation,start=None,end=None):
    if operation=='overview':
        indices=[]
        for j in range(16):
            target=pts[0]+(pts[-1]-pts[0])*j/15
            right=bisect.bisect_left(pts,target)
            candidates=[i for i in [right-1,right] if 0<=i<len(pts)]
            indices.append(min(candidates,key=lambda i:abs(pts[i]-target)))
        return sorted(set(indices))
    if start is None or end is None or not math.isfinite(start) or not math.isfinite(end) or not 0<=start<end:raise ValueError('valid finite window required')
    if start<pts[0]-1e-6 or end>pts[-1]+1e-6:raise ValueError('window outside native PTS support; use first/last native PTS bounds')
    ids=[i for i,t in enumerate(pts) if start<=t<=end]
    if not ids:raise ValueError('window contains no native frames')
    return ids
def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--manifest',type=Path,required=True);ap.add_argument('--alias',required=True);ap.add_argument('--operation',choices=['overview','window'],required=True);ap.add_argument('--start',type=float);ap.add_argument('--end',type=float);ap.add_argument('--roi',nargs=4,type=int);ap.add_argument('--output',type=Path,required=True);a=ap.parse_args()
    if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',a.alias):raise ValueError('invalid alias')
    m=json.loads(a.manifest.read_text());r=m['clips'][a.alias];root=Path(m['allowed_media_root']).resolve();p=Path(r['path']).resolve()
    if not p.is_relative_to(root) or not p.is_file():raise ValueError('media path outside allowlist root')
    for k in ['case','clip']:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',r[k]):raise ValueError('invalid manifest ID')
    if sha(p)!=r['sha256']:raise ValueError('media hash mismatch')
    pts,dims=timeline(p);ids=select_pts(pts,a.operation,a.start,a.end);roi=a.roi
    if roi:
        x0,y0,x1,y1=roi;w,h=dims
        if not 0<=x0<x1<=w or not 0<=y0<y1<=h:raise ValueError('invalid ROI')
    tool_hash=sha(Path(__file__))
    request={'version':VERSION,'tool_code_sha256':tool_hash,'sha256':r['sha256'],'operation':a.operation,'start':a.start,'end':a.end,'roi':roi,'indices':ids,'decoder':av.__version__}
    request_id=hashlib.sha256(json.dumps(request,sort_keys=True).encode()).hexdigest()[:24]
    a.output.mkdir(parents=True,exist_ok=True);ledger=[];page=[];wanted=set(ids);page_number=0
    def save_page():
        nonlocal page_number
        page_number+=1;cw,ch=480,270;image=Image.new('RGB',(4*cw,math.ceil(len(page)/4)*(ch+24)+30),'#eeeeee');d=ImageDraw.Draw(image)
        d.text((8,7),f'{a.alias} {a.operation} | native frames, display resize only',fill='black')
        for k,(i,im) in enumerate(page):
            im.thumbnail((cw,ch),Image.Resampling.LANCZOS);x=(k%4)*cw;y=30+(k//4)*(ch+24)
            d.text((x+5,y+3),f'frame={i} pts={pts[i]:.6f}s',fill='black');image.paste(im,(x+(cw-im.width)//2,y+24))
        eid=f'{r["case"]}_{r["clip"]}_{request_id}_{page_number}';dest=a.output/(eid+'.jpg');image.save(dest,quality=94)
        ledger.append(dict(evidence_id=eid,case=r['case'],clip=r['clip'],role=r['role'],path=dest.name,sha256=sha(dest),video_sha256=r['sha256'],operation='overview' if a.operation=='overview' else 'native_window',coverage_kind='sparse' if a.operation=='overview' else 'consecutive_native',native_frame_indices=[i for i,_ in page],native_pts_seconds=[pts[i] for i,_ in page],native_dimensions=dims,crop_xyxy=roi,display_cell=[cw,ch],request_id=request_id,request_native_frame_indices=ids,certified_interval_s=[a.start,a.end] if a.operation=='window' else None,continuous_interval_certified=a.operation=='window',created_utc=datetime.now(timezone.utc).isoformat(),tool_version=VERSION,tool_code_sha256=tool_hash,decoder_version=av.__version__))
        page.clear()
    with av.open(str(p)) as c:
        s=c.streams.video[0];s.codec_context.thread_count=1
        for i,f in enumerate(c.decode(s)):
            if i not in wanted:continue
            im=f.to_image()
            if roi:im=im.crop(tuple(roi))
            # Scale before buffering; native index and PTS remain unchanged.
            im.thumbnail((480,270),Image.Resampling.LANCZOS);page.append((i,im))
            if len(page)==16:save_page()
    if page:save_page()
    if sha(p)!=r['sha256']:raise ValueError('media changed during extraction; discard evidence')
    output=a.output/(request_id+'.jsonl')
    output.write_text(''.join(json.dumps(x)+'\n' for x in ledger),encoding='utf-8')
    print(json.dumps({'request_id':request_id,'ledger_path':str(output),'pages':len(ledger),'native_frames_selected':len(ids),'mode':'CPU-only observation; not a judgment'}))
if __name__=='__main__':main()
