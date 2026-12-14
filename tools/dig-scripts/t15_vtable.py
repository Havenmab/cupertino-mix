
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
targets={0x2c0b7f1ec:'10.0-A',0x2c0b82d18:'10.0-B',0x2c0b79300:'1.0-A',0x2c0b7ad20:'1.0-B',0x2c0b6fe64:'8/9/12',0x2c0b69f1c:'17/19'}
found={}
for sn,va,s,o in SEC:
    blob=d[o:o+s]
    for i in range(0,len(blob)-4):
        v=struct.unpack_from('<i',blob,i)[0]
        p=va+i
        tgt=p+v
        if tgt in targets:
            found.setdefault(targets[tgt],[]).append((sn,p))
for k,v in found.items():
    print(k,len(v),[(sn,hex(a)) for sn,a in v][:8])
