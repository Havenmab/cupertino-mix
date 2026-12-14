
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
    if o is None: return 0
    return struct.unpack_from('<i',d,o)[0]
def rdu(a):
    o=foff(a)
    if o is None: return 0
    return struct.unpack_from('<I',d,o)[0]
def rel(a): return a+rdi(a)
def indir_rel(field):
    v=rdi(field)
    if v & 1:
        p=(field+(v & ~1))
        q=rdi(p)
        return p+q, True
    return field+v, False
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
for desc in (0x2c0bf9bfc,0x2c0bf9c20,0x2c0bf9cb0):
    par,ind=indir_rel(desc+4)
    nm=cstr(rel(par+8)) if par else None
    print('CodingKeys @%#x parent=%#x indirect=%s name=%s' % (desc,par,ind,human(nm) if nm else nm))
print()
# TonalityMap / MelodicnessMap conformance scan with indirectable nominal
pr=[s for s in SEC if s[0]=='__swift5_proto'][0]
for target in (0x2c0bfbbe0, 0x2c0bfbbc4):
    found=[]
    for k in range(pr[2]//4):
        ent=pr[1]+k*4; cd=rel(ent)
        nom,ind=indir_rel(cd)
        if nom==target:
            pn=cstr(rel(rel(cd+4)+8))
            found.append((cd,human(pn) if pn else pn))
    print('conformances for %#x:' % target, found)
