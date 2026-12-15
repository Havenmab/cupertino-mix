import sys, os, json, subprocess
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/model-conversion')
import numpy as np
from downbeat_probe import mel_downbeat, make_conditioning, fit_frames, run_model, peaks

ONNX='/home/ubuntu/Documents/deepseek-harness/default-workspace/model-conversion/out_DownbeatTracker.onnx'
S={}
for name,sid,f32 in [('UF','943946671','/tmp/dbeat/pv_943946671.f32'),('LIB','1441164738','/tmp/dbeat/pv_1441164738.f32'),('SOY','1193701392','/tmp/dbeat/songs/pv_1193701392.f32')]:
    npy='/tmp/dbeat/mel_%s.npy'%name
    if os.path.exists(npy): mel=np.load(npy)
    else:
        mel=mel_downbeat(np.fromfile(f32,dtype=np.float32)); np.save(npy,mel)
    aa='/tmp/dbeat/songs/aa_%s.json'%sid if os.path.exists('/tmp/dbeat/songs/aa_%s.json'%sid) else '/tmp/aa_%s.json'%sid
    d=json.load(open(aa))['data'][0]['attributes']
    S[name]=dict(mel=mel, aa=d)
    print(name,'bpm',d['bpm'],'nbeats',len(d['beats']['beatsInMilliseconds']),'mel',mel.shape)

def build(mel, cond, lo=-60, hi=0, order='mel_cond'):
    m=(np.clip(mel,lo,hi)-lo)/(hi-lo)
    c=fit_frames(cond)
    m=fit_frames(m.astype(np.float32))
    x=np.concatenate([m,c],axis=1) if order=='mel_cond' else np.concatenate([c,m],axis=1)
    return x[None].astype(np.float32)

def tempo_top(tempo, k=6):
    am=tempo.argmax(1); mode=int(np.bincount(am).argmax()); frac=float(np.bincount(am).max()/len(am))
    tm=tempo.mean(0); top=np.argsort(tm)[-k:][::-1].tolist()
    return mode, frac, top, tm

def align(act, beats_ms, dur=29.976, thr=0.3, min_dist=5, tol_ms=55):
    idx,_=peaks(act, thresh=thr, min_dist=min_dist)
    pts=idx/100.0
    best=None
    truth=np.asarray(beats_ms)/1000.0
    # search shifts in 20ms steps
    for shift in np.arange(0, max(truth.max()-dur, 1), 0.02):
        inwin=truth[(truth>=shift)&(truth<=shift+dur)]
        if len(inwin)<10: continue
        rel=inwin-shift
        matched=0; used=set()
        for p in pts:
            j=np.argmin(np.abs(rel-p))
            if abs(rel[j]-p)*1000<=tol_ms: matched+=1
        cov=matched/max(1,len(inwin))
        prec=matched/max(1,len(pts))
        if best is None or cov>best[0]: best=(cov,prec,shift,matched,len(inwin),len(pts))
    return best, idx

def report(tag, o, beats_ms=None):
    tempo=o['output_tempo'][0]; bpb=o['output_bpb'][0]
    mode,frac,top,tm=tempo_top(tempo)
    bm=np.bincount(bpb.argmax(1)); bmode=int(bm.argmax()); bfrac=float(bm.max()/len(bpb))
    a=o['output_beats'][0]; bl=o['output_downbeats'][0]
    idx,_=peaks(a,3.3,3) # noop
    idxth,_=peaks(a,0.3,5)
    di=np.diff(idxth) if len(idxth)>2 else np.array([])
    res=dict(tag=tag, tempo_mode=mode, tempo_frac=round(frac,3), tempo_top=top,
             tempo_mean_best=round(float(tm.max()),2), bpb_mode=bmode, bpb_frac=round(bfrac,3),
             beats_max=round(float(a.max()),3), beats_mean=round(float(a.mean()),4),
             beats_peaks=len(idxth), beat_med_int=round(float(np.median(di)),1) if len(di) else None)
    if beats_ms is not None:
        best,_=align(a, beats_ms)
        res['align']=None if best is None else dict(coverage=round(best[0],3), precision=round(best[1],3), shift_s=round(best[2],2), matched=best[3], truth_in_win=best[4], peaks=best[5])
    print(json.dumps(res, ensure_ascii=False))
    return res

results=[]
# 1) conditioning ablation on UF
for kind in ['zero','one','negone','rand','ramp']:
    cond=make_conditioning(kind)
    x=build(S['UF']['mel'], cond, -60, 0, 'mel_cond')
    o=run_model(ONNX,x)
    results.append(report('UF cond='+kind, o, S['UF']['aa']['beats']['beatsInMilliseconds']))

# 2) order / norm ablation on UF
for order in ['cond_mel']:
    x=build(S['UF']['mel'], make_conditioning('zero'), -60, 0, order)
    results.append(report('UF order='+order, run_model(ONNX,x), S['UF']['aa']['beats']['beatsInMilliseconds']))
for lo in (-50,-60,-70):
    x=build(S['UF']['mel'], make_conditioning('zero'), lo, 0, 'mel_cond')
    results.append(report('UF clip=(%d,0)'%lo, run_model(ONNX,x), S['UF']['aa']['beats']['beatsInMilliseconds']))

# 3) per-song baseline clip(-60,0) zero
for name in ['UF','SOY','LIB']:
    x=build(S[name]['mel'], make_conditioning('zero'), -60, 0, 'mel_cond')
    results.append(report(name+' base clip(-60,0) cond=zero', run_model(ONNX,x), S[name]['aa']['beats']['beatsInMilliseconds']))

json.dump(results, open('/tmp/dbeat/cal4_results.json','w'), indent=1)
