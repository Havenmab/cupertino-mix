
import struct
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0); q=32; SEC=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',d,q)
    if cmd==0x19:
        sq=q+72
        for _s in range(struct.unpack_from('<I',d,q+64)[0]):
            sn=d[sq:sq+16].split(b'\x00')[0].decode()
            addr,size=struct.unpack_from('<2Q',d,sq+32); off=struct.unpack_from('<I',d,sq+48)[0]
            SEC.append((sn,addr,size,off)); sq+=80
    q+=cs
SECS={sn:(va,s,o) for sn,va,s,o in SEC}
targets=[0x2c0c0a8dc,0x2c0c0a8e6,0x2c0c0a8ee,0x2c0c0a8f9]
fm=SECS['__swift5_fieldmd']; blob=d[fm[2]:fm[2]+fm[1]]
res=[]
for i in range(len(blob)-4):
    v=struct.unpack_from('<i',blob,i)[0]
    p=fm[0]+i
    if p+v in targets:
        res.append((p,p+v))
print('relative pointers to case names:', [(hex(a),hex(b)) for a,b in res])
# find owning field descriptor: records at fd+16+12k, names at +8
for a,b in res:
    for fd in range(a-16-12*5, a+1, 4):
        if not (fm[0]<=fd<fm[0]+fm[1]): continue
        nf=struct.unpack_from('<I',d,fm[2]+(fd-fm[0])+12)[0] if 0<nf_ok else 0
        nf_ok=True
        try:
            nf=struct.unpack_from('<I',d,fm[2]+(fd-fm[0])+12)[0]
        except: continue
        if not (0<nf<12): continue
        recs=[fd+16+12*k for k in range(nf)]
        if a in [r+8 for r in recs]:
            print('  fd %#x nf=%d  record %#x -> %#x' % (fd,nf,a,b))
            # find type descriptor pointing at fd
            ty=SECS['__swift5_types']
            for k in range(ty[1]//4):
                ent=ty[0]+k*4
                off2=struct.unpack_from('<i',d,ty[2]+(ent-ty[0]))[0]
                desc=ent+off2
                for co in range(8,44,4):
                    po=struct.unpack_from('<i',d,ty[2]+(desc-ty[0])+co)[0]
                    if desc+co+po==fd:
                        namep=desc+8+struct.unpack_from('<i',d,ty[2]+(desc-ty[0])+8)[0]
                        o=namep-ty[0]
                        s=d[ty[2]+o:d.find(b'\x00',ty[2]+o)].decode('utf-8','replace')
                        print('    type desc %#x off +%d name=%r' % (desc,co,s))
