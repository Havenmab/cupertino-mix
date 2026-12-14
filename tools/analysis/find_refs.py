import struct, sys, re

BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text/_SonicKit_MusicKit'
d=open(BASE,'rb').read()
magic,cpu,sub,ft,ncmds,sc,fl,rs=struct.unpack_from('<8I',d,0)
q=32; secs=[]
for _ in range(ncmds):
    cmd,cs=struct.unpack_from('<II',d,q)
    if cmd==0x19:
        sq=q+72
        for _s in range(struct.unpack_from('<I',d,q+64)[0]):
            sn=d[sq:sq+16].split(b'\x00')[0].decode()
            addr,size=struct.unpack_from('<2Q',d,sq+32); off=struct.unpack_from('<I',d,sq+48)[0]
            secs.append((sn,addr,size,off)); sq+=80
    q+=cs

def find_str(s):
    b=s.encode()
    for sn,a,size,off in secs:
        blob=d[off:off+size]
        i=blob.find(b)
        if i>=0:
            return sn, a+i
    return None

for target in ['Tonalities are compatible', 'Trailing incoming loudness ratio', 'Melodicness is insignificant']:
    r=find_str(target)
    print('%-42s -> %s' % (target, ('%s %#x' % (r[0], r[1])) if r else None))
