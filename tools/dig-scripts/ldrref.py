import sys, re, struct
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/dig')
from asm import INSN
import xref
D=xref.d; SECS=xref.secs
def d_at(va, n=8):
    for sn,a,size,off in SECS:
        if a<=va<a+size:
            o=off+(va-a)
            if o+n<=len(D): return sn, D[o:o+n]
    return None, None
def adrp_ldr():
    out=[]
    n=len(INSN)
    for i in range(n):
        a,m,o=INSN[i]
        if m!='adrp': continue
        mm=re.match(r'(x\d+), 0x([0-9a-f]+)', o)
        if not mm: continue
        reg=mm.group(1); page=int(mm.group(2),16)
        for j in range(i+1, min(i+5,n)):
            a2,m2,o2=INSN[j]
            if m2 in ('ret','retab','b','bl'): break
            mm2=re.match(r'([dswxq]\d+), \[%s(?:, #0x([0-9a-f]+))?\]'%reg, o2)
            if mm2 and m2 in ('ldr','ldur'):
                imm=int(mm2.group(2),16) if mm2.group(2) else 0
                out.append((a, page+imm, mm2.group(1), m2, o2))
                break
    return out
if __name__=='__main__':
    lo=int(sys.argv[1],16); hi=int(sys.argv[2],16)
    for a,t,reg,m2,o2 in adrp_ldr():
        if lo<=t<hi:
            sn,b=d_at(t,8)
            vals=[]
            if b:
                vals.append('bytes='+b[:8].hex())
                if len(b)>=8: vals.append('d=%r'%struct.unpack_from('<d',b,0)[0])
                if len(b)>=4: vals.append('f32=%r'%struct.unpack_from('<f',b,0)[0])
            print('%#x %-6s %-14s -> %#x %s %s'%(a,m2,reg,t,('['+sn+']') if sn else '', ' '.join(vals)))
