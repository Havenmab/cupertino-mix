
import struct, os, sys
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
for fn in ['_SonicKit_MusicKit','SonicKit','MusicUnderstanding','MediaPlaybackCore']:
    d,S=segs(os.path.join(D,fn))
    found=[]
    for sg,vm,vs,fo,fs in S:
        blob=d[fo:fo+fs]
        for i in range(len(blob)-24):
            ev=[blob[i+2*k] for k in range(12)]; od=[blob[i+2*k+1] for k in range(12)]
            if sorted(ev)==list(range(12)) and len(set(od))==1:
                found.append((sg,vm+i,bytes(blob[i:i+24]).hex(),od[0]))
    print('==',fn,'hits',len(found))
    for f in found[:10]: print('  ',f[0],hex(f[1]),f[2],'flag',f[3])
