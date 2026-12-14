
import sys, bisect, re
ASM='/tmp/ma.asm'
lo=int(sys.argv[1],16); hi=int(sys.argv[2],16)
pat=re.compile(r'^\s*([0-9a-f]{6,}):')
out=[]
started=False
for line in open(ASM, errors='replace'):
    m=pat.match(line)
    if m:
        a=int(m.group(1),16)
        if a < lo: continue
        if a > hi: break
        started=True
    if started: out.append(line.rstrip())
print('\n'.join(out))
