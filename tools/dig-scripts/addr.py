import struct, sys
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0)
q=32; secs=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',d,q)
    if cmd==0x19:
        sq=q+72
        for _s in range(struct.unpack_from('<I',d,q+64)[0]):
            sn=d[sq:sq+16].split(b'\x00')[0].decode()
            addr,size=struct.unpack_from('<2Q',d,sq+32); off=struct.unpack_from('<I',d,sq+48)[0]
            secs.append((sn,addr,size,off)); sq+=80
    q+=cs

def resolve(va):
    for sn,a,size,off in secs:
        if a <= va < a+size:
            o=off+(va-a)
            e=d.find(b'\x00',o)
            raw=d[o:o+min(e-o if e>=0 else 400,400)]
            return sn, o, raw
    return None

def allsecs():
    return secs

for arg in sys.argv[1:]:
    va=int(arg,16)
    r=resolve(va)
    if not r: print('%#x -> (no section)'%va); continue
    sn,o,raw=r
    try:
        s=raw.decode('utf-8')
    except Exception:
        s=repr(raw[:80])
    print('%#x -> %-16s fileoff=%#x  %r' % (va,sn,o,s))
