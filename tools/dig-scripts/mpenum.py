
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
def cstr(va):
    for sn,a,s,o in SEC:
        if a<=va<a+s:
            off=o+(va-a); e=d.find(b'\x00',off)
            return d[off:e].decode('utf-8','replace')
    return None
mp=SECS['__swift5_mpenum']
print('mpenum size',hex(mp[1]))
blob=d[mp[2]:mp[2]+mp[1]]
for i in range(0,len(blob)-8,8):
    off=struct.unpack_from('<i',blob,i)[0]
    tgt=mp[0]+i+off
    s=cstr(tgt)
    print('%#x -> %#x %r' % (mp[0]+i,tgt,s))
