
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

# locate the case strings
rs_va,rs_sz,rs_off=SECS['__swift5_reflstr']
blob=d[rs_off:rs_off+rs_sz]
targets={}
for name in [b'identical',b'similar',b'compatible',b'incompatible']:
    poss=[]; i=0
    while True:
        i=blob.find(name+b'\x00',i)
        if i<0: break
        poss.append(rs_va+i); i+=1
    targets[name]=poss
for k,v in targets.items(): print(k,[hex(x) for x in v])

# scan fieldmd for records pointing to those addresses
fm_va,fm_sz,fm_off=SECS['__swift5_fieldmd']
hits=[]
for base in range(fm_va, fm_va+fm_sz-12, 12):
    if rdu(base+12-12) is None: continue
    nptr=rel(base+8)
    s=cstr(nptr)
    if s is None: continue
    if s in ('identical','similar','compatible','incompatible'):
        hits.append((base,s))
print('fieldmd records:',[(hex(b),s) for b,s in hits])
# group by fieldmd descriptor: for each candidate fd (start before records), find type descriptors
ty_va,ty_sz,_=SECS['__swift5_types']
for b,s in hits[:20]:
    print('record',hex(b),s,'near fd candidates:')
    for cand in range(b-16-24*4, b+1, 4):
        if sec_of(cand)!='__swift5_fieldmd': continue
        nf=rdu(cand+12)
        if not (0<nf<10): continue
        # check that this fd's records include b
        if any(cand+16+i*12==b for i in range(nf)):
            for k in range(ty_sz//4):
                desc=rel(ty_va+k*4)
                for co in (12,16,20,24,28):
                    if rel(desc+co)==cand:
                        print('   fd',hex(cand),'nf',nf,'-> type',human(cstr(rel(desc+8))),hex(desc),'off',co)
