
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
def foff(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return o+(a-va)
def rdi(a): return struct.unpack_from('<i',d,foff(a))[0]
def rdu(a): return struct.unpack_from('<I',d,foff(a))[0]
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
def typename(desc):
    try: return human(cstr(rel(desc+8)))
    except: return None
for desc in (0x2c0bf9bfc,0x2c0bf9c20,0x2c0bf9cb0):
    par=rel(desc+4)
    print('CodingKeys @%#x  parent=%#x %s' % (desc,par,typename(par)))
print()
# conformances: dump raw table size and first entries
pr=SECS['__swift5_proto']
print('__swift5_proto size',hex(pr[1]),'entries',pr[1]//4)
for k in range(min(5,pr[1]//4)):
    ent=pr[0]+k*4; cd=rel(ent)
    print('  ent %#x -> cd %#x  t=%s p=%s' % (ent,cd,typename(rel(cd)),typename(rel(cd+4))))
print()
# search all conformances whose nominal descriptor is TonalityMap or MelodicnessMap
for k in range(pr[1]//4):
    ent=pr[0]+k*4; cd=rel(ent)
    t=rel(cd)
    if t in (0x2c0bfbbe0,0x2c0bfbbc4,0x2c0bfbbfc):
        print('  MATCH conformance @%#x nominal=%s proto=%s' % (cd,typename(t),typename(rel(cd+4))))
