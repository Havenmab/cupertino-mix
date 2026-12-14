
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
def foff(a):
    for sn,va,s,o in SEC:
        if va<=a<va+s: return o+(a-va)
def rdi(a): return struct.unpack_from('<i',d,foff(a))[0]
def rel(a): return a+rdi(a)
def rawstr(a,n=40):
    o=foff(a); e=d.find(b'\x00',o); return d[o:min(e,o+n)]
for fd,label in [(0x2c0c05ba0,'TonalityMap'),(0x2c0c05bd4,'Tonality'),(0x2c0c05b6c,'MelodicnessMap')]:
    nf=struct.unpack_from('<I',d,foff(fd)+12)[0]
    print('##',label,'fd',hex(fd),'nf',nf)
    for i in range(nf):
        rec=fd+16+i*12
        tptr=rel(rec+4); nptr=rel(rec+8)
        print('   rec',i,'type',hex(tptr),rawstr(tptr,32),'name',rawstr(nptr,16))
