import struct, os, bisect
D='/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
_p=os.path.join(D,'dyld_shared_cache_arm64e')
_d=open(_p,'rb').read()
IMGS=[]
off=0x2d368; cnt=0x129e
for i in range(cnt):
    po=struct.unpack_from('<I',_d,off+i*32+28)[0]
    la=struct.unpack_from('<Q',_d,off+i*32+16)[0]
    e=_d.find(b'\x00',po)
    IMGS.append((la,_d[po:e].decode('utf-8','replace')))
IMGS.sort()
_ADDR=[x[0] for x in IMGS]
def which(a):
    i=bisect.bisect_right(_ADDR,a)-1
    if i<0: return None
    la,path=IMGS[i]
    nxt=_ADDR[i+1] if i+1<len(_ADDR) else 1<<64
    return path, la, nxt
if __name__=='__main__':
    import sys
    for s in sys.argv[1:]:
        a=int(s,16)
        r=which(a)
        print('%#x -> %s' % (a, ('%s  [img %#x .. %#x)'%(r[0],r[1],r[2])) if r else None))
