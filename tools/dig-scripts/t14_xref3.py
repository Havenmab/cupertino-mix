
import re, bisect, json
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
consts=json.load(open('/tmp/consts.json'))
addr2name={}
for name,lst in consts.items():
    for sn,a in lst: addr2name[a]=name
pat_adrp=re.compile(r'adrp\s+x(\d+), (0x[0-9a-f]+)')
pat_add=re.compile(r'add\s+x(\d+), x(\d+), #(0x[0-9a-f]+|\d+)$')
pat_ld=re.compile(r'(ldr|ldur|ldp|ldrsh|ldrsw)\s+([dxsw]\d+), \[x(\d+)(?:, #(0x[0-9a-f]+|\d+))?\]')
reg={}
out=[]
for a,t in ins:
    ma=pat_adrp.search(t)
    if ma: reg[ma.group(1)]=int(ma.group(2),16); continue
    mb=pat_add.search(t)
    if mb:
        d,s,imm=mb.group(1),mb.group(2),mb.group(3)
        if s in reg: reg[d]=reg[s]+(int(imm,16) if imm.startswith('0x') else int(imm))
        continue
    mc=pat_ld.search(t)
    if mc and mc.group(3) in reg:
        base=reg[mc.group(3)]
        imm=int(mc.group(4),16) if mc.group(4) else 0
        tgt=base+imm
        if tgt in addr2name:
            out.append((a,fn(a),addr2name[tgt],tgt,t))
seen=set(); 
for a,f,name,tgt,t in out:
    k=(a,tgt)
    if k in seen: continue
    seen.add(k)
    print('%#x fn=%#x %-6s @%#x  %s' % (a,f,name,tgt,t[:50]))
