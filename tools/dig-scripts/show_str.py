
import struct,sys
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0)
q=32; SEC=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',d,q)
    if cmd==0x19:
        sq=q+72
        for _s in range(struct.unpack_from('<I',d,q+64)[0]):
            sn=d[sq:sq+16].split(b'\x00')[0].decode()
            addr,size=struct.unpack_from('<2Q',d,sq+32); off=struct.unpack_from('<I',d,sq+48)[0]
            SEC.append((sn,addr,size,off)); sq+=80
    q+=cs
def cstr(a):
    for sn,va,size,off in SEC:
        if va<=a<va+size:
            o=off+(a-va); e=d.find(b'\x00',o)
            return d[o:e].decode('utf-8','replace')
    return None
for a in [0x2c0c1bd30,0x2c0c1bd80,0x2c0c1bdd0,0x2c0c1be30,0x2c0c1be90,0x2c0c1c7b0,0x2c0c1c810,0x2c0c1c870,0x2c0c1b600,0x2c0c1b5a0]:
    print('%#x %r' % (a, cstr(a)))
