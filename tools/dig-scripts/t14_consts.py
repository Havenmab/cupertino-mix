
import struct, re, bisect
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
vals={10.0:'10.0',15.0:'15.0',20.0:'20.0',50.0:'50.0',75.0:'75.0',100.0:'100.0',17.0:'17.0',0.75:'0.75',0.001:'0.001',8.0:'8.0',0.5:'0.5'}
found={}
for sn,va,s,o in SEC:
    blob=d[o:o+s]
    for i in range(0,len(blob)-8,8):
        v=struct.unpack_from('<d',blob,i)[0]
        for val,name in vals.items():
            if v==val:
                found.setdefault(name,[]).append((sn,va+i))
for name in ['10.0','15.0','20.0','50.0','75.0','100.0','17.0','0.75','0.001','8.0']:
    lst=found.get(name,[])
    print('%-6s %d 处: %s' % (name,len(lst),[ (sn,hex(a)) for sn,a in lst][:6]))
# save address set for xref
import json
json.dump({k:[[sn,a] for sn,a in v] for k,v in found.items()}, open('/tmp/consts.json','w'))
