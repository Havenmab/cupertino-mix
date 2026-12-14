
import struct, os
D='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text'
def segs(path):
    d=open(path,'rb').read()
    magic,cpu,sub,ft,ncmds,sc,fl,res=struct.unpack_from('<8I',d,0); q=32; S=[]
    for _ in range(ncmds):
        cmd,cs=struct.unpack_from('<II',d,q)
        if cmd==0x19:
            sg=d[q+8:q+24].split(b'\x00')[0].decode()
            vm,vs,fo,fs=struct.unpack_from('<4Q',d,q+24); S.append((sg,vm,vs,fo,fs))
        q+=cs
    return d,S
def scan(blob, stride, constflag):
    out=[]
    n=len(blob)
    for i in range(n-12*stride):
        vals=[blob[i+k*stride] for k in range(12)]
        if sorted(vals)!=list(range(12)): continue
        if constflag:
            fl=[blob[i+k*stride+1] for k in range(12)]
            if len(set(fl))!=1: continue
        out.append(i)
    return out
for fn in ['_SonicKit_MusicKit','SonicKit','MusicUnderstanding','MediaPlaybackCore']:
    d,S=segs(os.path.join(D,fn))
    for sg,vm,vs,fo,fs in S:
        blob=d[fo:fo+fs]
        for stride in (1,2,4,8):
            h=scan(blob,stride,False)
            for i in h[:6]:
                print(fn,sg,'stride',stride,hex(vm+i),bytes(blob[i:i+12*stride]).hex())
