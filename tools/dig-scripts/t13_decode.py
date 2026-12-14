
import struct, re, bisect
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
def find_all(needle):
    b=needle.encode()+b'\x00'; out=[]
    for sn,va,s,o in SEC:
        blob=d[o:o+s]; i=0
        while True:
            i=blob.find(b,i)
            if i<0: break
            out.append((sn,va+i)); i+=1
    return out
names={}
for w in ['beginning','ending','percentDeviation','start','main','end']:
    names[w]=find_all(w)
    print(w,[ (sn,hex(a)) for sn,a in names[w]][:8])
# enclosing function of 0x2c0b52198
addr=re.compile(r'^([0-9a-f]+):')
pro=[]
for line in open('/tmp/ma.asm',errors='replace'):
    m=addr.match(line)
    if m and 'pacibsp' in line: pro.append(int(m.group(1),16))
i=bisect.bisect_right(pro,0x2c0b52198)-1
print('enclosing fn', hex(pro[i]), 'next', hex(pro[i+1]) if i+1<len(pro) else '?')
lo,hi=pro[i], (pro[i+1] if i+1<len(pro) else pro[i]+0x600)
targets=set()
for sn,arr in [(k,v) for k,v in names.items()]:
    for s,a in arr: targets.add((a,sn,k))
# scan asm in range for adrp/add pairs
lines=[l for l in open('/tmp/ma.asm',errors='replace')]
sel=[]
for idx,l in enumerate(lines):
    m=addr.match(l)
    if m and lo<=int(m.group(1),16)<hi: sel.append((idx,l.rstrip()))
pat_adrp=re.compile(r'adrp\s+x(\d+), (0x[0-9a-f]+)')
pat_add=re.compile(r'add\s+x(\d+), x\1, #(0x[0-9a-f]+|\d+)')
page={}
for idx,l in sel:
    ma=pat_adrp.search(l)
    if ma: page[ma.group(1)]=int(ma.group(2),16); continue
    mb=pat_add.search(l)
    if mb and mb.group(1) in page:
        imm=int(mb.group(2),16) if mb.group(2).startswith('0x') else int(mb.group(2))
        tgt=page[mb.group(1)]+imm
        for a,sn,k in targets:
            if a==tgt: print('  %s  -> %s %s' % (l.strip()[:60],k,sn))
