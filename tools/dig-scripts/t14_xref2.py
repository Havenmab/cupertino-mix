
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
pat_ld=re.compile(r'(ldr|ldur|ldp)\s+d(\d+), \[x(\d+)(?:, #(0x[0-9a-f]+|\d+))?\]')
page={}
seen=set()
out=[]
for a,t in ins:
    ma=pat_adrp.search(t)
    if ma: page[ma.group(1)]=(a,int(ma.group(2),16)); continue
    mb=pat_ld.search(t)
    if mb and mb.group(3) in page:
        pa,pv=page[mb.group(3)]
        imm=int(mb.group(4),16) if mb.group(4) else 0
        tgt=pv+imm
        if tgt in addr2name:
            key=(a,tgt)
            if key in seen: continue
            seen.add(key)
            out.append((a,fn(a),addr2name[tgt],tgt,t))
for a,f,name,tgt,t in out:
    print('%#x fn=%#x %-6s @%#x  %s' % (a,f,name,tgt,t[:44]))
