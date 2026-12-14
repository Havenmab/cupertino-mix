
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

def sec_of(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return sn
    return None
def foff(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return o+(a-va)
    return None
def rdi(a):
    o=foff(a); return struct.unpack_from('<i',d,o)[0] if o is not None else 0
def rdu(a):
    o=foff(a); return struct.unpack_from('<I',d,o)[0] if o is not None else 0
def rdu16(a):
    o=foff(a); return struct.unpack_from('<H',d,o)[0] if o is not None else 0
def rel(a): return a+rdi(a)
def cstr(a):
    o=foff(a)
    if o is None: return None
    e=d.find(b'\x00',o)
    try: return d[o:e].decode('utf-8')
    except: return d[o:e].decode('utf-8','replace')
def human(s):
    if not s: return s
    out,i=[],2 if s.startswith('$s') else 0
    if s.startswith('$S'): i=2
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[j:j+n]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s

ts=[s for s in SEC if s[0]=='__swift5_types'][0]
va,size=ts[1],ts[2]
wants=sys.argv[1:] or ['Tonality']
for k in range(size//4):
    desc=rel(va+k*4)
    flags=rdu(desc); kind=flags&0x1F
    nm=cstr(rel(desc+8))
    if not nm: continue
    h=human(nm)
    if not any(w.lower() in h.lower() for w in wants): continue
    print('## %s kind=%d desc=%#x' % (h,kind,desc))
    if kind in (17,16):     # struct / class
        fo_off, nrec = (16,12)  # FieldDescriptor: field records start at +16, 12 bytes each
        fd=rel(desc+12)          # struct: FieldDescriptor is at +12? name@+8 -> next (+12) mangled?
        # search plausible field descriptor
        for cand_off in (12,16,20,24):
            fd=rel(desc+cand_off)
            if sec_of(fd)!='__swift5_fieldmd': continue
            nf=rdu(fd+12)
            if not (0<nf<200): continue
            print('   fieldmd@%#x nf=%d kind=%d recsize=%d' % (fd,nf,rdu16(fd+8),rdu16(fd+10)))
            for i in range(nf):
                rec=fd+16+i*12
                flags_f=rdu(rec)
                ftype=rel(rec+4); fname=rel(rec+8)
                print('     [%2d] flags=%#x name=%r type=%r  (%s,%s)' % (i,flags_f,cstr(fname),human(cstr(ftype)),sec_of(fname),sec_of(ftype)))
            break
    elif kind==18:  # enum
        for cand_off in (12,16,20,24):
            fd=rel(desc+cand_off)
            if sec_of(fd)!='__swift5_fieldmd': continue
            nf=rdu(fd+12)
            if not (0<nf<200): continue
            print('   fieldmd@%#x nf=%d' % (fd,nf))
            for i in range(nf):
                rec=fd+16+i*12
                ftype=rel(rec+4); fname=rel(rec+8)
                print('     [%2d] name=%r type=%r' % (i,cstr(fname),human(cstr(ftype))))
            break
        # enum descriptor extras
        pay=rdu(desc+16); ncases=rdu(desc+20)  # rough
        print('   enumdesc +16=%d +20=%d' % (pay,ncases))
