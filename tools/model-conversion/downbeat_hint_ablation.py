import sys, os, json
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/model-conversion')
import numpy as np
from downbeat_probe import make_conditioning, fit_frames, run_model, peaks

ONNX='/home/ubuntu/Documents/deepseek-harness/default-workspace/model-conversion/out_DownbeatTracker.onnx'
mel=np.load('/tmp/dbeat/mel_UF.npy')
aa=json.load(open('/tmp/aa_943946671.json'))['data'][0]['attributes']
beats_ms=np.asarray(aa['beats']['beatsInMilliseconds'])/1000.0
def build(mel, cond, lo=-60, hi=0, order='mel_cond'):
    m=(np.clip(mel,lo,hi)-lo)/(hi-lo)
    m=fit_frames(m.astype(np.float32)); c=fit_frames(np.asarray(cond,dtype=np.float32))
    x=np.concatenate([m,c],axis=1) if order=='mel_cond' else np.concatenate([c,m],axis=1)
    return x[None].astype(np.float32)

def align(act, shift=0.22, dur=29.976, thr=0.3, tol=0.055):
    idx,_=peaks(act, thresh=thr, min_dist=5); pts=idx/100.0
    inwin=beats_ms[(beats_ms>=shift)&(beats_ms<=shift+dur)]-shift
    matched=sum(1 for p in pts if np.min(np.abs(inwin-p))<=tol)
    return matched, len(pts), len(inwin)

def run(tag, cond):
    o=run_model(ONNX, build(mel,cond))
    tempo=o['output_tempo'][0]; bpb=o['output_bpb'][0]
    am=tempo.argmax(1); mode=int(np.bincount(am).argmax()); frac=float(np.bincount(am).max()/len(am))
    tm=tempo.mean(0); top=np.argsort(tm)[-5:][::-1].tolist()
    bmode=int(np.bincount(bpb.argmax(1)).argmax())
    m,np_,nt=align(o['output_beats'][0])
    print('%-34s tempo mode=%3d(%.2f) top=%s bpb=%d | peaks=%d matched=%d/%d | beats_mean=%.4f' % (tag,mode,frac,top,bmode,np_,m,nt,float(o['output_beats'][0].mean())))
    return o

# pulse train at truth beats (preview-relative, 100 fps)
def pulse(bpm, phase=0.0, ch=0, seq=4096):
    c=np.zeros((seq,3),dtype=np.float32)
    t=np.arange(seq)/100.0
    period=60.0/bpm
    for k in range(int(seq/100.0/period)+2):
        i=int(round((phase+k*period)*100))
        if 0<=i<seq: c[max(0,i-1):min(seq,i+2),ch]=1.0
    return c

z=make_conditioning('zero')
run('cond=zero', z)
c=pulse(114.0, phase=0.22); run('cond=beat pulse 114 ch0', c)
c2=pulse(150.0, phase=0.22); run('cond=beat pulse 150 ch0', c2)
# tempo/timeSig constant hints in ch1/ch2 (normalized guesses)
c3=z.copy(); c3[:,1]=114/250.0; c3[:,2]=4/12.0; run('cond=tempo114/250, bpb4/12 ch1,ch2', c3)
c4=z.copy(); c4[:,1]=150/250.0; c4[:,2]=3/12.0; run('cond=tempo150/250, bpb3/12 ch1,ch2', c4)
# pulse + hints combined
c5=pulse(114.0, phase=0.22); c5[:,1]=114/250.0; c5[:,2]=4/12.0; run('cond=pulse114 + tempo114 + bpb4', c5)
c6=pulse(150.0, phase=0.22); c6[:,1]=150/250.0; c6[:,2]=3/12.0; run('cond=pulse150 + tempo150 + bpb3', c6)
