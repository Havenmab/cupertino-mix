
import re, bisect, json, struct
lines=[l for l in open('/tmp/ma.asm',errors='replace')]
addr_re=re.compile(r'^\s*([0-9a-f]+):\s+(.*)$')
pro=[]
ins=[]
for l in lines:
    m=addr_re.match(l)
    if not m: continue
    a=int(m.group(1),16); t=m.group(2).strip()
    ins.append((a,t,l))
    if t=='pacibsp': pro.append(a)
def fn(a):
    i=bisect.bisect_right(pro,a)-1
    return pro[i] if i>=0 else 0
consts=json.load(open('/tmp/consts.json'))
addr2name={}
for name,lst in consts.items():
    for sn,a in lst: addr2name[a]=name
pat_adrp=re.compile(r'adrp\s+x(\d+), (0x[0-9a-f]+)')
pat_ldr=re.compile(r'ldr\s+d(\d+), \[x(\d+)(?:, #(0x[0-9a-f]+|\d+))?\]')
page={}
print('== ldr d from scored constants ==')
for a,t,l in ins:
    ma=pat_adrp.search(t)
    if ma: page[ma.group(1)]=(a,int(ma.group(2),16)); continue
    mb=pat_ldr.search(t)
    if mb and mb.group(2) in page:
        pa,pv=page[mb.group(2)]
        imm=int(mb.group(3),16) if mb.group(3) else 0
        tgt=pv+imm
        if tgt in addr2name and a-pa<12:
            print('  %#x fn=%#x  %s   -> %s @%#x' % (a,fn(a),t[:46],addr2name[tgt],tgt))
print()
print('== fmov immediates ==')
for a,t,l in ins:
    m=re.match(r'fmov\s+d(\d+), #([0-9.]+)$',t)
    if m:
        print('  %#x fn=%#x  %s' % (a,fn(a),t))
