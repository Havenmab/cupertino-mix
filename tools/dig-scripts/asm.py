import re, sys
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/dig')
from xref import cstr, sec_of, strings_in
ASM='/tmp/ma.asm'
INSN=[]
rx=re.compile(r'^([0-9a-f]+):\s+([^\s;]+)\s*(.*)$')
for line in open(ASM):
    m=rx.match(line.rstrip('\n'))
    if m:
        INSN.append((int(m.group(1),16), m.group(2), m.group(3).strip()))
IDX={a:i for i,(a,_,_) in enumerate(INSN)}
def at(addr):
    return IDX.get(addr)
def show(addr, before=12, after=12):
    i=IDX.get(addr)
    if i is None: return 'no insn at %#x'%addr
    lo=max(0,i-before); hi=min(len(INSN),i+after+1)
    return '\n'.join('%x: %-8s %s'%(a,m,o) for a,m,o in INSN[lo:hi])

# adrp/add pair -> target
def refs():
    out=[]
    n=len(INSN)
    for i in range(n):
        a,m,o=INSN[i]
        if m!='adrp': continue
        mm=re.match(r'(x\d+), 0x([0-9a-f]+)', o)
        if not mm: continue
        reg=mm.group(1); page=int(mm.group(2),16)
        for j in range(i+1, min(i+4, n)):
            a2,m2,o2=INSN[j]
            mm2=re.match(r'%s, %s, #0x([0-9a-f]+)'%(reg,reg), o2)
            if mm2:
                out.append((a, page+int(mm2.group(1),16), j))
                break
            if m2=='add': break
            if m2 in ('bl','b','ret','retab'): break
    return out
REFS=None
def get_refs():
    global REFS
    if REFS is None: REFS=refs()
    return REFS
def refs_to_range(lo,hi):
    return [(a,t) for a,t,_ in get_refs() if lo<=t<hi]
