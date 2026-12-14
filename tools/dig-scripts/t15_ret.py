
import re
lines=[l for l in open('/tmp/ma.asm',errors='replace')]
lo,hi=0x2c0b71200,0x2c0b71a4c
prev=[]
sel=[]
for l in lines:
    m=re.match(r'^\s*([0-9a-f]+):\s+(.*)$',l)
    if not m: continue
    a=int(m.group(1),16)
    if lo<=a<hi: sel.append((a,m.group(2).strip()))
for i,(a,t) in enumerate(sel):
    if t=='retab':
        print('--- retab @%#x' % a)
        for j in range(max(0,i-6),i+1):
            print('    %#x %s' % (sel[j][0], sel[j][1][:60]))
