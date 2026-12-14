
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
def rdi(a):
    return struct.unpack_from('<i',d,foff(a))[0]
def rdu(a):
    return struct.unpack_from('<I',d,foff(a))[0]
def rel(a): return a+rdi(a)
def cstr(a):
    o=foff(a)
    if o is None: return None
    e=d.find(b'\x00',o); return d[o:e].decode('utf-8','replace')
def human(s):
    out,i=[],2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[j:j+n]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s
ty_va,ty_sz,_=SECS['__swift5_types']
for k in range(ty_sz//4):
    desc=rel(ty_va+k*4)
    nm=cstr(rel(desc+8))
    if not nm: continue
    h=human(nm)
    if h in ('MusicalCompatibility','Relationship','Melodicness','MelodicnessMap'):
        print('==',h,'desc',hex(desc),'flags',hex(rdu(desc)),'kind',rdu(desc)&0x1f)
        for off in range(12,40,4):
            p=rel(desc+off); s=sec_of(p)
            print('   +%d -> %#x %s' % (off,p,s))
            if s=='__swift5_fieldmd':
                nf=rdu(p+12)
                if 0<nf<20:
                    names=[]
                    for i in range(nf):
                        rec=p+16+i*12
                        names.append((cstr(rel(rec+8)), human(cstr(rel(rec+4)))))
                    print('      nf',nf,names)
