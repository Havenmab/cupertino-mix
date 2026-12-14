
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
hits=[]
for sg,vm,vs,fo,fs in SEG:
    if sg=='__LINKEDIT': continue
    d=mm[fo:fo+vs]; n=len(d)
    for i in range(0,n-24):
        ev=[d[i+2*k] for k in range(12)]
        od=[d[i+2*k+1] for k in range(12)]
        if sorted(ev)==list(range(12)) and len(set(od))==1 and od[0]<=1:
            hits.append((sg,vm+i,bytes(d[i:i+24]).hex(),od[0]))
print('hits',len(hits))
for h in hits: print(h[0],hex(h[1]),h[2],'flag',h[3])
