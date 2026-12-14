import struct, sys
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0)
q=32; SEC=[]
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
    for sn,x,s,o in SEC:
        if x<=a<x+s: return sn
    return None
def foff(a):
    for sn,x,s,o in SEC:
        if x<=a<x+s: return o+(a-x)
    return None
def rdi(a):
    o=foff(a); return struct.unpack_from('<i',d,o)[0] if o is not None else 0
def rdu(a):
    o=foff(a); return struct.unpack_from('<I',d,o)[0] if o is not None else 0
def rel(a): return a+rdi(a)
def cstr(a):
    o=foff(a)
    if o is None: return None
    e=d.find(b'\x00',o)
    return d[o:e].decode('utf-8','replace')
def human(s):
    if not s: return s
    out,i=[],2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[i:j]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s
tsec=[s for s in SEC if s[0]=='__swift5_types'][0]
va,size=tsec[1],tsec[2]
want=sys.argv[1] if len(sys.argv)>1 else 'BeatStability'
for k in range(size//4):
    ent=va+k*4; desc=rel(ent); nm=cstr(rel(desc+8))
    if not nm: continue
    h=human(nm)
    if want.lower() not in h.lower(): continue
    print('##', h)
    for fo in (12,16,20):
        fd=rel(desc+fo)
        if sec_of(fd)!='__swift5_fieldmd': continue
        nf=rdu(fd+12)
        if not (0<nf<60): continue
        rows=[]
        for i in range(nf):
            rec=fd+16+12*i
            tn=rel(rec+4); nn=rel(rec+8)
            rows.append((cstr(nn), human(cstr(tn)) if cstr(tn) else None, sec_of(nn)))
        print('  +%d nf=%d' % (fo,nf))
        for r in rows:
            print('    %-24s %s   [%s]' % (r[0], r[1], r[2]))
        break
