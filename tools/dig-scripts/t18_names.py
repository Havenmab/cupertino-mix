
import struct
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0); q=32; SEC=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',d,q)
    if cmd==0x19:
        sq=q+72
        for _s in range(struct.unpack_from('<I',d,q+64)[0]):
            sn=d[sq:sq+16].split(b'\x00')[0].decode()
            addr,size=struct.unpack_from('<2Q',d,sq+32); off=struct.unpack_from('<I',d,sq+48)[0]
            SEC.append((sn,addr,size,off)); sq+=80
    q+=cs
def foff(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return o+(a-va)
def rdi(a):
    o=foff(a)
    return struct.unpack_from('<i',d,o)[0] if o is not None else 0
def rdu(a):
    o=foff(a)
    return struct.unpack_from('<I',d,o)[0] if o is not None else 0
def rel(a): return a+rdi(a)
def cstr(a):
    o=foff(a)
    if o is None: return None
    e=d.find(b'\x00',o); return d[o:e].decode('utf-8','replace')
def human(s):
    if not s: return s
    out,i=[],2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[j:j+n]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s
import glob,os
D='/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
MAP=[]
for p in sorted(glob.glob(os.path.join(D,'dyld_shared_cache_arm64e*'))):
    head=open(p,'rb').read(0x400)
    if not head.startswith(b'dyld_v1'): continue
    mo,mc=struct.unpack_from('<II',head,0x10)
    for i in range(mc):
        o=mo+i*32
        addr,size,fo=struct.unpack_from('<QQQ',head,o); MAP.append((addr,size,fo,p))
MAP.sort()
def resolve(a):
    for addr,size,fo,p in MAP:
        if addr<=a<addr+size: return p, fo+(a-addr)
    return None,None
def readq(a):
    p,o=resolve(a)
    if not p: return None
    with open(p,'rb') as fh:
        fh.seek(o); return struct.unpack_from('<Q',fh.read(8))[0]
for ctor in (0x2dd7bfdd8,0x2dd7bfe68,0x2dd7bfef8,0x2dd7bff88):
    base=ctor
    nameptr=readq(base+0x70)
    fn2=readq(base+0x08)
    print('entry %#x: ctor=%#x  +0x08=%#x  +0x70=%#x' % (base, readq(base), fn2, nameptr or 0))
    if nameptr and 0x2c0a76000<=nameptr<0x2c0c36250:
        kind=rdu(nameptr)&0x1f
        nm=cstr(rel(nameptr+8))
        print('     -> type kind=%d name=%s' % (kind, human(nm) if nm else nm))
        # also try +0x68 and +0x60
    for off in (0x60,0x68,0x78):
        w=readq(base+off)
        if w and 0x2c0a76000<=w<0x2c0c36250:
            k=rdu(w)&0x1f
            nm=cstr(rel(w+8))
            if k in (16,17,18) and nm: print('     +%#x -> kind=%d %s' % (off,k,human(nm)))
