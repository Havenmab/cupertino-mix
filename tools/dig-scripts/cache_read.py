
import struct, mmap, sys
CACHE='/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld/dyld_shared_cache_arm64e.73'
f=open(CACHE,'rb'); mm=mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ)
# segment map for _SonicKit_MusicKit (from load commands at 6774784)
img=6774784
magic,cpu,sub,ft,ncmds,sc,fl,res=struct.unpack_from('<8I',mm,img); q=img+32; SEG=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',mm,q)
    if cmd==0x19:
        sg=bytes(mm[q+8:q+24]).split(b'\x00')[0].decode()
        vm,vs,fo,fs=struct.unpack_from('<4Q',mm,q+24)
        SEG.append((sg,vm,vs,fo,fs))
    q+=cs
def rd(addr,n):
    for sg,vm,vs,fo,fs in SEG:
        if vm<=addr<vm+vs:
            o=fo+(addr-vm)
            return mm[o:o+n], sg
    return None,None
lo=int(sys.argv[1],16); n=int(sys.argv[2]) if len(sys.argv)>2 else 64
b,sg=rd(lo,n)
print('seg',sg,'addr',hex(lo))
for i in range(0,len(b),16):
    chunk=b[i:i+16]
    print('%#x  %-48s %s' % (lo+i, ' '.join('%02x'%c for c in chunk), ''.join(chr(c) if 32<=c<127 else '.' for c in chunk)))
