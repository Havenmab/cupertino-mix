
import struct, glob, os
D='/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
MAP=[]
for p in sorted(glob.glob(os.path.join(D,'dyld_shared_cache_arm64e*'))):
    head=open(p,'rb').read(0x400)
    if not head.startswith(b'dyld_v1'): continue
    mo,mc=struct.unpack_from('<II',head,0x10)
    for i in range(mc):
        o=mo+i*32
        addr,size,fo=struct.unpack_from('<QQQ',head,o)
        MAP.append((addr,size,fo,p))
MAP.sort()
def resolve(a):
    for addr,size,fo,p in MAP:
        if addr<=a<addr+size: return p, fo+(a-addr)
    return None,None
targets=set()
for f in [0x2c0b67280,0x2c0b672b8,0x2c0b672e8,0x2c0b67318,0x2c0b67348,0x2c0b6738c,
          0x2c0b7f1ec,0x2c0b82d18,0x2c0b79300,0x2c0b7ad20]:
    targets.add(f)
segs=[('__AUTH_CONST',0x2dd7b4998,0x19ee0),('__DATA_CONST',0x2d9c91358,0x11b8),('__AUTH',0x2e414d8e8,0x12e8),('__DATA',0x2e27caab0,0x32378)]
for name,va,size in segs:
    p,o=resolve(va)
    if not p: print(name,'unmapped'); continue
    with open(p,'rb') as fh:
        fh.seek(o); data=fh.read(size)
    hits=[]
    for i in range(0,len(data)-8,8):
        q=struct.unpack_from('<Q',data,i)[0]
        v=q & 0x0000ffffffffffff
        if v in targets: hits.append((hex(va+i),hex(v)))
    print(name,'hits:',hits[:10])
