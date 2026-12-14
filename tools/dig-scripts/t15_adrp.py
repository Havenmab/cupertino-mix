
import re, bisect
lines=[l for l in open('/tmp/ma.asm',errors='replace')]
addr_re=re.compile(r'^\s*([0-9a-f]+):\s+(.*)$')
pro=[]; ins=[]
for l in lines:
    m=addr_re.match(l)
    if not m: continue
    a=int(m.group(1),16); t=m.group(2).strip()
    ins.append((a,t))
    if t=='pacibsp': pro.append(a)
def fn(a):
    i=bisect.bisect_right(pro,a)-1
    return pro[i] if i>=0 else 0
targets={0x2c0b7f1ec:'10.0-A',0x2c0b82d18:'10.0-B',0x2c0b79300:'1.0-A',0x2c0b7ad20:'1.0-B'}
pat_adrp=re.compile(r'adrp\s+x(\d+), (0x[0-9a-f]+)')
pat_add=re.compile(r'add\s+x(\d+), x(\d+), #(0x[0-9a-f]+|\d+)$')
reg={}
for a,t in ins:
    ma=pat_adrp.search(t)
    if ma: reg[ma.group(1)]=int(ma.group(2),16); continue
    mb=pat_add.search(t)
    if mb:
        d,s,imm=mb.group(1),mb.group(2),mb.group(3)
        if s in reg:
            v=reg[s]+(int(imm,16) if imm.startswith('0x') else int(imm))
            reg[d]=v
            if v in targets:
                print('add @%#x -> %s  (fn=%#x)' % (a,targets[v],fn(a)))
            continue
    # movz/movk sequences to build address
