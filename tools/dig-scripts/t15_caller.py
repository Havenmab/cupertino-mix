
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
i=bisect.bisect_right(pro,0x2c0b7de08)-1
f=pro[i]; end=pro[i+1] if i+1<len(pro) else f+0x900
print('enclosing fn %#x  size %d' % (f, end-f))
cmps=[]
for a,t in ins:
    if a<f: continue
    if a>=end: break
    m=re.match(r'cmp\s+([wx]\d+), #(0x[0-9a-f]+|\d+)$',t)
    if m:
        v=int(m.group(2),16) if m.group(2).startswith('0x') else int(m.group(2))
        cmps.append((a,m.group(1),v))
print('cmps:',[ (hex(a),r,v) for a,r,v in cmps][:40])
