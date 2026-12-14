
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
def sec_of(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return sn
def foff(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return o+(a-va)
def rdi(a):
    o=foff(a); return struct.unpack_from('<i',d,o)[0]
def rdu(a):
    o=foff(a); return struct.unpack_from('<I',d,o)[0]
def rel(a): return a+rdi(a)
def cstr(a):
    o=foff(a)
    if o is None: return None
    e=d.find(b'\x00',o)
    return d[o:e].decode('utf-8','replace')
def human(s):
    out,i=[],2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[j:j+n]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s
ts=[s for s in SEC if s[0]=='__swift5_types'][0]
for k in range(ts[2]//4):
    desc=rel(ts[1]+k*4)
    kind=rdu(desc)&0x1F
    nm=cstr(rel(desc+8))
    if not nm: continue
    for co in (12,16,20,24,28):
        fd=rel(desc+co)
        if sec_of(fd)!='__swift5_fieldmd': continue
        nf=rdu(fd+12)
        if not (0<nf<40): continue
        cases=[]
        bad=False
        for i in range(nf):
            rec=fd+16+i*12
            n2=cstr(rel(rec+8))
            if not n2 or len(n2)>40: bad=True; break
            cases.append(n2)
        if bad: continue
        if 'similar' in cases or ('identical' in cases and 'incompatible' in cases):
            print('%-28s kind=%d cases=%s desc=%#x off=+%d' % (human(nm),kind,cases,desc,co))
