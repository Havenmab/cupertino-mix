
import re, sys, struct

ASM='/tmp/ma.asm'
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

def find_all(needle):
    b=needle.encode(); out=[]
    for sn,va,size,off in SEC:
        blob=d[off:off+size]; i=0
        while True:
            i=blob.find(b,i)
            if i<0: break
            out.append((sn,va+i)); i+=1
    return out

targets={}
for t in ['Tonalities are compatible','Melodicness is insignificant','Tonalities identical','Tonality','tonal','melodicness','similar']:
    targets[t]=find_all(t)

addrs=set()
for t,lst in targets.items():
    for sn,a in lst: addrs.add(a)

# scan asm
pat_adrp=re.compile(r'^\s*([0-9a-f]+):\s+adrp\s+x(\d+), (0x[0-9a-f]+)')
pat_add =re.compile(r'^\s*([0-9a-f]+):\s+add\s+x(\d+), x\2, #(0x[0-9a-f]+|\d+)')
page={}
hits=[]
cur=None
for idx,line in enumerate(open(ASM, errors='replace')):
    m=pat_adrp.match(line)
    if m:
        insn=int(m.group(1),16); page[m.group(2)]=int(m.group(3),16); cur=(insn, int(m.group(3),16))
        continue
    m=pat_add.match(line)
    if m:
        insn=int(m.group(1),16); reg=m.group(2)
        if reg in page:
            imm=int(m.group(3),16) if m.group(3).startswith('0x') else int(m.group(3))
            tgt=page[reg]+imm
            if tgt in addrs:
                # find string
                s=None
                for tt,lst in targets.items():
                    for sn,a in lst:
                        if a==tgt: s=(tt,sn)
                hits.append((insn, tgt, s))
for h in hits: print('%#x -> %#x %s' % (h[0],h[1],h[2]))
print('total', len(hits))
