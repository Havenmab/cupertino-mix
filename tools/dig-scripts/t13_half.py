
import re, bisect
addr=re.compile(r'^([0-9a-f]+):')
ins=[]
for line in open('/tmp/ma.asm',errors='replace'):
    m=addr.match(line)
    if not m: continue
    ins.append((int(m.group(1),16), line.split(':',1)[1].strip(), line))
# find strh w?, [xN] / [xN,#2] / [xN,#4] triples within 6 instructions
pat=re.compile(r'strh\s+(w\d+), \[(x\d+)(?:, #(0x[0-9a-f]+))?\]')
pat2=re.compile(r'ldrh\s+(w\d+), \[(x\d+)(?:, #(0x[0-9a-f]+))?\]')
def find(pat,label):
    for i,(a,t,line) in enumerate(ins):
        m=pat.search(t)
        if not m: continue
        reg=m.group(2); off=m.group(3) or '0x0'
        if off!='0x0': continue
        offs={0}
        for j in range(i+1, min(i+8,len(ins))):
            m2=pat.search(ins[j][1])
            if m2 and m2.group(2)==reg:
                offs.add(int(m2.group(3) or '0x0',16))
            if len(offs)>=3: break
        if offs=={0,2,4}:
            print('%s triple at %#x  %s' % (label,a,ins[i][1]))
find(pat,'strh')
print('---')
find(pat2,'ldrh')
