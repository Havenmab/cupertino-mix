
import struct, glob, os, sys
D='/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
MAP=[]
for p in sorted(glob.glob(os.path.join(D,'dyld_shared_cache_arm64e*'))):
    d=open(p,'rb').read(0x400)
    mappingOffset,mappingCount=struct.unpack_from('<II',d,0x10)
    for i in range(mappingCount):
        o=mappingOffset+i*32
        addr,size,fo=struct.unpack_from('<QQQ',d,o)
        MAP.append((addr,size,fo,p))
MAP.sort()
def resolve(a):
    for addr,size,fo,p in MAP:
        if addr<=a<addr+size:
            return p, fo+(a-addr)
    return None,None
if __name__=='__main__':
    lo=int(sys.argv[1],16); n=int(sys.argv[2]) if len(sys.argv)>2 else 64
    p,o=resolve(lo)
    print('file',os.path.basename(p) if p else None,'off',hex(o) if o else None,'addr',hex(lo))
    if p:
        f=open(p,'rb'); f.seek(o); b=f.read(n)
        for i in range(0,len(b),16):
            c=b[i:i+16]
            print('%#x  %-47s %s' % (lo+i,' '.join('%02x'%x for x in c),''.join(chr(x) if 32<=x<127 else '.' for x in c)))
