
import struct, mmap
CACHE='/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e.73'
f=open(CACHE,'rb'); mm=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
img=6774784
magic,cpu,sub,ft,ncmds,sc,fl,res=struct.unpack_from('<8I',mm,img); q=img+32; SEG=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',mm,q)
    if cmd==0x19:
        sg=bytes(mm[q+8:q+24]).split(b'\x00')[0].decode()
        vm,vs,fo,fs=struct.unpack_from('<4Q',mm,q+24)
        SEG.append((sg,vm,vs,fo,fs))
    q+=cs
def data(vm0,vs,fo):
    return mm[fo:fo+vs]
hits=[]
for sg,vm,vs,fo,fs in SEG:
    if sg in ('__LINKEDIT',): continue
    d=data(vm,vs,fo)
    n=len(d)
    i=0
    while i < n-24:
        ok=True
        for k in range(12):
            a=d[i+2*k]; b=d[i+2*k+1]
            if a>=12 or b>2: ok=False; break
        if ok:
            hits.append((sg,vm+i,bytes(d[i:i+24]).hex()))
            i+=24
        else:
            i+=1
print('hits',len(hits))
for h in hits[:40]: print(h[0],hex(h[1]),h[2])
