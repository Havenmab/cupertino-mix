import sys, struct, re
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/dig')
from asm import INSN, IDX
import xref
D=xref.d
def d64(va):
    r=xref.sec_of(va)
    if not r: return None
    sn,a,size,off=r
    o=off+(va-a)
    if o+8>len(D): return None
    return struct.unpack_from('<d',D,o)[0]
def dump(start, end):
    i=IDX[start]; out=[]
    n=len(INSN)
    while i<n:
        a,m,o=INSN[i]
        if a>end: break
        extra=''
        if m=='adrp':
            mm=re.match(r'(x\d+|w\d+), 0x([0-9a-f]+)', o)
            if mm:
                page=int(mm.group(2),16); reg=mm.group(1)
                for j in range(i+1, min(i+3,n)):
                    a2,m2,o2=INSN[j]
                    mm2=re.match(r'%s, %s, #0x([0-9a-f]+)'%(reg,reg), o2)
                    if mm2:
                        tgt=page+int(mm2.group(1),16)
                        v=d64(tgt)
                        extra=' ; -> %#x' % tgt
                        if v is not None and abs(v)<1e9: extra+=' double=%r' % v
                        break
        out.append('%x: %-10s %s%s' % (a,m,o,extra))
        i+=1
    return '\n'.join(out)
if __name__=='__main__':
    print(dump(int(sys.argv[1],16), int(sys.argv[2],16)))
