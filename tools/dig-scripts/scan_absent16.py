
import re, bisect
addr=re.compile(r'^([0-9a-f]+):')
pro=[]; ins=[]
for line in open('/tmp/ma.asm',errors='replace'):
    m=addr.match(line)
    if not m: continue
    a=int(m.group(1),16)
    if 'pacibsp' in line: pro.append(a)
    ins.append((a,line.split(':',1)[1].strip()))
def fn(a):
    i=bisect.bisect_right(pro,a)-1
    return pro[i] if i>=0 else 0
print('cmp/and with #0x300 (16-bit absent test):')
seen=set()
for a,t in ins:
    if re.search(r'#0x300\b',t) and ('cmp' in t or 'and' in t or 'ubfx' in t):
        f=fn(a)
        print('  %#x  fn=%#x  %s' % (a,f,t))
        seen.add(f)
print('functions:',[hex(x) for x in sorted(seen)])
