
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
targets={0x2c0b7f1ec:'10.0-A',0x2c0b82d18:'10.0-B',0x2c0b79300:'1.0-A',0x2c0b7ad20:'1.0-B',0x2c0b6fe64:'8/9/12(fn)',0x2c0b69f1c:'17/19(fn)',0x2c0b705fc:'12-body'}
# image data segments
segs=[('__AUTH_CONST',0x2dd7b4998,0x19ee0),('__DATA_CONST',0x2d9c91358,0x11b8),('__AUTH',0x2e414d8e8,0x12e8),('__DATA',0x2e27caab0,0x32378)]
for name,va,size in segs:
    p,o=resolve(va)
    if not p: print(name,'unmapped'); continue
    data=open(p,'rb').read()[o:o+size] if size>0 else b''
    hits={}
    for i in range(0,len(data)-8):
        q=struct.unpack_from('<Q',data,i)[0]
        for mask,label in ((0x0fffffffffffffff,'40bit'),):
            v=q & mask
            if v in targets: hits.setdefault(targets[v],[]).append(va+i)
    print(name,'hits:',{k:[hex(x) for x in v[:4]] for k,v in hits.items()})
