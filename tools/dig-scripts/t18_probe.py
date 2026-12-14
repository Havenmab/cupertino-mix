
import re, bisect, struct
# 1) scan carved __TEXT for absolute pointers to scorer fns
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
targets={0x2c0b7f1ec:'10.0-A',0x2c0b82d18:'10.0-B',0x2c0b79300:'1.0-A',0x2c0b7ad20:'1.0-B',0x2c0b7c764:'strategy-impl'}
hits=[]
for sn,va,s,o in SEC:
    blob=d[o:o+s]
    for i in range(0,len(blob)-8,8):
        v=struct.unpack_from('<Q',blob,i)[0]
        if v in targets: hits.append((sn,hex(va+i),targets[v]))
print('absolute ptr hits:',hits[:20], 'total',len(hits))
# 2) ldrb from #0xa9
lines=[l for l in open('/tmp/ma.asm',errors='replace')]
addr_re=re.compile(r'^\s*([0-9a-f]+):\s+(.*)$')
pro=[]; ins=[]
for l in lines:
    m=addr_re.match(l)
    if not m: continue
    a=int(m.group(1),16); t=m.group(2).strip()
    ins.append((a,t))
    if t=='pacibsp': pro.append(a)
def fn(a):
    i=bisect.bisect_right(pro,a)-1
    return pro[i] if i>=0 else 0
print('--- ldrb ...,#0xa9] sites ---')
for a,t in ins:
    if re.search(r'ldrb\s+w\d+, \[x\d+, #0xa9\]',t):
        print('  %#x fn=%#x  %s' % (a,fn(a),t))
