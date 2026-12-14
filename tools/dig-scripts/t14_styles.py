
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
calls=[(i,a) for i,(a,t) in enumerate(ins) if re.search(r'bl\s+0x2c0b65adc',t)]
print('total',len(calls))
for i,a in calls[12:]:
    print('--- %#x fn=%#x' % (a,fn_of:=pro[bisect.bisect_right(pro,a)-1]))
    for j in range(i-3,i+1):
        print('     %#x %s' % (ins[j][0], ins[j][1][:56]))
print()
fns=[0x2c0b69f1c,0x2c0b6fe64,0x2c0b705fc,0x2c0b74eac,0x2c0b75570,0x2c0b78540,0x2c0b79300,0x2c0b7ad20,0x2c0b7f1ec]
for f in fns:
    i=bisect.bisect_right(pro,f)-1
    end=pro[i+1] if i+1<len(pro) else f+0x800
    cmps=[]
    for a,t in ins:
        if a<f: continue
        if a>=end: break
        m=re.match(r'cmp\s+[wx]\d+, #(0x[0-9a-f]+|\d+)$',t)
        if m:
            v=int(m.group(1),16) if m.group(1).startswith('0x') else int(m.group(1))
            cmps.append((a,v))
    print('fn %#x size=%d  cmps: %s' % (f,end-f,[ (hex(a),v) for a,v in cmps][:14]))
