import struct, sys, re
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0)
q=32; secs={}
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',d,q)
    if cmd==0x19:
        sq=q+72
        for _s in range(struct.unpack_from('<I',d,q+64)[0]):
            sn=d[sq:sq+16].split(b'\x00')[0].decode()
            addr,size=struct.unpack_from('<2Q',d,sq+32); off=struct.unpack_from('<I',d,sq+48)[0]
            secs[sn]=(addr,size,off); sq+=80
    q+=cs

def foff(va):
    for sn,(a,size,off) in secs.items():
        if a<=va<a+size: return off+(va-a)
    return None
def u32(va):
    o=foff(va)
    return struct.unpack_from('<I',d,o)[0] if o is not None else None
def i32(va):
    o=foff(va)
    return struct.unpack_from('<i',d,o)[0] if o is not None else None
def cstr(va):
    o=foff(va)
    if o is None: return None
    e=d.find(b'\x00',o)
    try: return d[o:e].decode('utf-8')
    except: return d[o:e].decode('latin-1')

def human(s):
    out=[]; i=2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[i:j]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s

def all_types():
    a,size,off=secs['__swift5_types']
    res={}
    for k in range(size//4):
        ent=a+k*4
        desc=ent+i32(ent)
        no=i32(desc+8)
        nm=cstr(desc+8+no) if no is not None else None
        if nm: res.setdefault(nm,[]).append(desc)
    return res

TYPES=all_types()

def fields_of(desc):
    kind=u32(desc) or 0
    fo=i32(desc+0x10)
    if fo is None: return None
    fd=desc+0x10+fo
    k,recsize,num=struct.unpack_from('<III',d,foff(fd))
    out=[]
    for i in range(num):
        r=fd+12+i*recsize
        flags,noff,tref=struct.unpack_from('<III',d,foff(r))
        nm=cstr(fd+noff)
        tn=cstr(r+tref) if tref else ''
        out.append((nm,human(tn or ''),flags,hex(tref)))
    return k,num,out

def dump(name):
    for desc in TYPES.get(name,[]):
        print('%s desc=%#x kind=%#x' % (name,desc,u32(desc) or 0))
        f=fields_of(desc)
        if not f: print('  (none)'); continue
        k,num,fl=f
        print('  fdkind=%d numFields=%d'%(k,num))
        for nm,tn,flags,tr in fl:
            print('    %-30s : %-30s flags=%#x %s' % (nm,tn,flags,tr))

if __name__=='__main__':
    for n in sys.argv[1:]:
        dump(n)
