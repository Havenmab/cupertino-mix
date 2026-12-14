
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
rs=SECS['__swift5_reflstr']
blob=d[rs[2]:rs[2]+rs[1]]
tgt=rs[0]+blob.find(b'relationship\x00')
print('relationship string @%#x' % tgt)
fm=SECS['__swift5_fieldmd']
fblob=d[fm[2]:fm[2]+fm[1]]
hits=[]
for i in range(len(fblob)-4):
    v=struct.unpack_from('<i',fblob,i)[0]
    p=fm[0]+i
    if p+v==tgt: hits.append(p)
print('fieldmd record positions:',[hex(h) for h in hits])
ty=SECS['__swift5_types']
for h in hits:
    rec=h-8   # name pointer is at record+8
    for fd in range(rec-16-12*12, rec+1, 4):
        if not (fm[0]<=fd<fm[0]+fm[1]): continue
        try: nf=struct.unpack_from('<I',d,fm[2]+(fd-fm[0])+12)[0]
        except: continue
        if not (0<nf<40): continue
        if not any(fd+16+12*k+8==h for k in range(nf)): continue
        names=[cstr(rel(fd+16+12*k+8)) for k in range(nf)]
        print('  fd %#x nf=%d fields=%s' % (fd,nf,names))
        for k in range(ty[1]//4):
            ent=ty[0]+k*4; desc=rel(ent)
            for co in range(8,44,4):
                po=struct.unpack_from('<i',d,ty[2]+(desc-ty[0])+co)[0]
                if desc+co+po==fd:
                    nm=cstr(rel(desc+8))
                    print('    owner=%s (desc %#x kind=%d)' % (human(nm),desc,rdu(desc)&0x1f))
