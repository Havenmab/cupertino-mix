
import re, bisect
addr=re.compile(r'^([0-9a-f]+):')
pro=[]; ins=[]
for line in open('/tmp/ma.asm',errors='replace'):
    m=addr.match(line)
    if not m: continue
    a=int(m.group(1),16)
    if 'pacibsp' in line: pro.append(a)
    ins.append((a,line.split(':',1)[1].strip()))
# style comparisons
c9=[];c11=[]
for a,t in ins:
    m=re.match(r'cmp\s+[wx]\d+, #0x9$',t)
    if m: c9.append(a)
    m=re.match(r'cmp\s+[wx]\d+, #0x11$',t)
    if m: c11.append(a)
def fn(a):
    i=bisect.bisect_right(pro,a)-1
    return pro[i] if i>=0 else 0
print('cmp #9 sites:',len(c9))
print('cmp #9 in scoring-ish fns (near 0x2c0b6/0x2c0b7):')
for a in c9:
    f=fn(a)
    if 0x2c0b60000<=f<=0x2c0b80000:
        print('   %#x  fn=%#x' % (a,f))
print('cmp #0x11 sites:',len(c11))
for a in c11:
    print('   %#x  fn=%#x' % (a,fn(a)))
