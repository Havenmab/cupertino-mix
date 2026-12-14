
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
def sec_of(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return sn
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
ty=SECS['__swift5_types']
want={'TransitionInfo','TransitionInfoStorage','TonalityMap','MelodicnessMap','LoudnessMap','SubjectiveSongAttributeMap','MusicAnalysis','BeatStabilityMap'}
for k in range(ty[1]//4):
    ent=ty[0]+k*4; desc=rel(ent)
    nm=cstr(rel(desc+8))
    if not nm: continue
    h=human(nm)
    if h not in want and not h.endswith('.TonalityMap'):
        continue
    kind=rdu(desc)&0x1f
    print('== %s kind=%d desc=%#x' % (h,kind,desc))
    for co in (12,16,20,24):
        fd=rel(desc+co)
        if sec_of(fd)!='__swift5_fieldmd': continue
        nf=rdu(fd+12)
        if not (0<nf<80): continue
        print('   fd %#x nf=%d' % (fd,nf))
        for i in range(nf):
            rec=fd+16+i*12
            print('     %-24s %s' % (cstr(rel(rec+8)), human(cstr(rel(rec+4)) or '')))
        break
