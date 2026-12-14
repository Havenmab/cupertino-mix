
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
SECS={sn:(va,s,o) for sn,va,s,o in SEC}
def rdi(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return struct.unpack_from('<i',d,o+(a-va))[0]
    return 0
def rdu(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return struct.unpack_from('<I',d,o+(a-va))[0]
    return 0
def rel(a): return a+rdi(a)
def cstr(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s:
            p=o+(a-va); e=d.find(b'\x00',p)
            return d[p:e].decode('utf-8','replace')
def human(s):
    out,i=[],2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[j:j+n]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s
ty=SECS['__swift5_types']
print('== enums with cases [start,main,end] ==')
for k in range(ty[1]//4):
    ent=ty[0]+k*4; desc=rel(ent)
    if (rdu(desc)&0x1f)!=18: continue
    nm=cstr(rel(desc+8))
    for co in (12,16,20,24,28):
        fd=rel(desc+co)
        sec=None
        for sn,va,s,o in SEC:
            if va<=fd<va+s: sec=sn
        if sec!='__swift5_fieldmd': continue
        nf=rdu(fd+12)
        if not (0<nf<20): continue
        cases=[cstr(rel(fd+16+i*12+8)) for i in range(nf)]
        if cases==['start','main','end']:
            print('  %-40s desc=%#x fd=%#x' % (human(nm),desc,fd))
        break
print()
print('== protocol conformances of TonalityMap desc 0x2c0bfbbe0 ==')
pr=SECS['__swift5_proto']
for k in range(pr[1]//4):
    ent=pr[0]+k*4
    cd=rel(ent)
    tdesc=rel(cd)
    if tdesc==0x2c0bfbbe0:
        pdesc=rel(cd+4)
        pn=cstr(rel(pdesc+8))
        print('  conformance @%#x protocol=%s' % (cd,human(pn) if pn else pn))
