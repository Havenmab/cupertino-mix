import sys
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/dig')
from asm import INSN, IDX, get_refs
from xref import sec_of, cstr
def func_range(addr):
    i=IDX[addr]; start=None
    for k in range(i,0,-1):
        a,m,o=INSN[k]
        if m=='pacibsp':
            pa,pm,po=INSN[k-1]
            if pm in ('retab','ret','brk','b'):
                start=k; break
    if start is None: return None
    end=None
    for k in range(start+1,len(INSN)):
        a,m,o=INSN[k]
        if m=='pacibsp':
            pa,pm,po=INSN[k-1]
            if pm in ('retab','ret','brk','b'):
                end=INSN[k-1][0]; break
    return INSN[start][0], (end if end else INSN[-1][0])
def logs(addr, limit=40):
    r=func_range(addr)
    if not r: return None, []
    lo,hi=r
    out=[]
    for a,t,j in get_refs():
        if lo<=a<=hi:
            s=sec_of(t)
            if s and s[0]=='__oslogstring':
                out.append((a,cstr(t)))
    return r, out[:limit]
if __name__=='__main__':
    for s in sys.argv[1:]:
        a=int(s,16); r,o=logs(a)
        print('%#x in %s'%(a, ('%#x..%#x'%r) if r else None))
        for x,y in o: print('   %#x %s'%(x,y[:150]))
