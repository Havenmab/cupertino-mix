import struct, re, sys, collections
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
def sec_of(va):
    for sn,a,size,off in secs:
        if a <= va < a+size: return sn,a,size,off
    return None
def cstr(va):
    r=sec_of(va)
    if not r: return None
    sn,a,size,off=r; o=off+(va-a); e=d.find(b'\x00',o)
    return d[o:e].decode('utf-8','replace')
def strings_in(secname, rx):
    out=[]
    for sn,a,size,off in secs:
        if sn!=secname: continue
        blob=d[off:off+size]; base=off; i=0
        while i<len(blob):
            j=blob.find(b'\x00',i)
            if j<0: j=len(blob)
            s=blob[i:j]
            if s:
                try: t=s.decode('utf-8')
                except: t=s.decode('latin-1')
                if rx.search(t): out.append((a+i, t))
            i=j+1
    return out
