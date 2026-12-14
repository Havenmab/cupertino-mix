"""Parse __swift5_proto conformance descriptors -> type name -> witness table -> entries.
Witness tables live in .79.dylddata, so read them via cache2 (vaddr mapping), not the carve image.
Run: python3 dig/witness.py
"""
import sys, struct
sys.path.insert(0,'/home/ubuntu/Documents/deepseek-harness/default-workspace/dig')
import xref, swift_fields as S, cache2, imgmap
D=xref.d
def rd(va,n):
    r=xref.sec_of(va)
    if not r: return None
    sn,a,size,off=r; o=off+(va-a); return D[o:o+n]
rev={}
for name,descs in S.TYPES.items():
    for d in descs: rev.setdefault(d,name)
sn,a,size,off=[x for x in xref.secs if x[0]=='__swift5_proto'][0]
for k in range(size//4):
    ent=a+k*4
    fd=ent+struct.unpack_from('<i',D,off+k*4)[0]
    b=rd(fd,16)
    if not b: continue
    proto,typeref,wt,flags=struct.unpack('<iiii',b)
    td=fd+4+typeref
    nm=rev.get(td)
    if nm and ('Strategy' in nm or 'Catalog' in nm):
        wt_va=fd+8+wt
        print('%s\n  conformance=%#x witness_table=%#x' % (nm, fd, wt_va))
        p,o=cache2.resolve(wt_va)
        if p:
            f=open(p,'rb'); f.seek(o); blob=f.read(0xa0)
            vals=[struct.unpack_from('<Q',blob,i)[0] for i in range(0,len(blob),8)]
            for i,v in enumerate(vals):
                if 0x2c0a76000<=v<0x2c0c37000:
                    print('    +%02x %#x' % (i*8, v))
