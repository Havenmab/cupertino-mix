import struct, sys, os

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

def sec_of(addr):
    for sn,a,s,o in SEC:
        if a<=addr<a+s: return sn
    return None
def foff(addr):
    for sn,a,s,o in SEC:
        if a<=addr<a+s: return o+(addr-a)
    return None
def rd8(addr):
    o=foff(addr); return d[o] if o is not None else None
def rdi(addr):
    o=foff(addr); return struct.unpack_from('<i',d,o)[0] if o is not None else 0
def rdu(addr):
    o=foff(addr); return struct.unpack_from('<I',d,o)[0] if o is not None else 0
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
            n=int(s[i:j]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s

types_sec=[s for s in SEC if s[0]=='__swift5_types'][0]
va,size,off=types_sec[1],types_sec[2],types_sec[3]

def analyze(want):
    for k in range(size//4):
        ent=va+k*4
        desc=rel(ent)
        nm=cstr(rel(desc+8))
        if not nm: continue
        h=human(nm)
        if want.lower() not in h.lower(): continue
        print('##', h, '@', hex(desc))
        for fo in (12,16,20,24):
            fd=rel(desc+fo)
            if sec_of(fd)!='__swift5_fieldmd': continue
            nf=rdu(fd+12)
            if not (0<nf<80): continue
            recs=[]
            ok=True
            for i in range(nf):
                rec=fd+16+12*i
                nt=rel(rec); tt=rel(rec+4)
                sn_sec=sec_of(nt); st_sec=sec_of(tt)
                if sn_sec is None or st_sec is None: ok=False; break
                recs.append((cstr(nt), cstr(tt), sn_sec, st_sec))
            if not ok: continue
            print('  fields@+%d nf=%d' % (fo, nf))
            for r in recs:
                print('    %-28s %s' % (r[0], human(r[1]) if r[1] else r[1]))
            break

analyze(sys.argv[1] if len(sys.argv)>1 else 'BeatStability')
