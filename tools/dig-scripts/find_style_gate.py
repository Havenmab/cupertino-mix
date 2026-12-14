
import re
pat=re.compile(r'^\s*([0-9a-f]+):\s+(.*)$')
ins=[]
for line in open('/tmp/ma.asm',errors='replace'):
    m=pat.match(line)
    if m: ins.append((int(m.group(1),16), m.group(2).strip()))
# find cmp #0x11 and cmp #0x9 near each other
out=[]
for i,(a,t) in enumerate(ins):
    if re.search(r'cmp\s+[wx]\d+, #0x11$', t):
        for j in range(max(0,i-6), min(len(ins), i+7)):
            if re.search(r'cmp\s+[wx]\d+, #0x9$', ins[j][1]):
                out.append((ins[i][0], ins[j][0]))
                break
for a,b in out[:20]: print('cmp#9 at %#x, cmp#0x11 at %#x' % (b,a))
print('count',len(out))
