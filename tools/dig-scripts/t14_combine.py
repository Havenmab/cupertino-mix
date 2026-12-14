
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
idx={a:i for i,(a,t) in enumerate(ins)}
targets=['0x2c0b65adc']
for i,(a,t) in enumerate(ins):
    m=re.search(r'bl\s+(0x[0-9a-f]+)',t)
    if m and m.group(1) in targets:
        print('=== call %#x fn=%#x' % (a,fn(a)))
        for j in range(max(0,i-12),i+1):
            print('    %#x %s' % (ins[j][0], ins[j][1][:60]))
