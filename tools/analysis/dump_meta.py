import struct, sys, os, re
BASE='/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text'

def sections(path):
    d = open(path,'rb').read()
    magic,cpu,sub,ftype,ncmds,sizeofcmds,flags,res = struct.unpack_from('<8I', d, 0)
    q=32; out={}
    for _ in range(ncmds):
        cmd,cmdsize = struct.unpack_from('<II', d,q)
        if cmd==0x19:
            nsects = struct.unpack_from('<I', d,q+64)[0]; sq=q+72
            for _s in range(nsects):
                sn = d[sq:sq+16].split(b'\x00')[0].decode()
                addr,size = struct.unpack_from('<2Q', d,sq+32)
                off = struct.unpack_from('<I', d,sq+48)[0]
                out[sn]=(addr,size,off)
                sq+=80
        q+=cmdsize
    return d,out

def dump_strings(d, sec):
    va,size,off = sec
    blob = d[off:off+size]
    return [s.decode('utf-8','replace') for s in blob.split(b'\x00') if s]

def human(s):
    out,i=[],2 if s.startswith('$s') else 0
    while i<len(s):
        j=i
        while j<len(s) and s[j].isdigit(): j+=1
        if j>i:
            n=int(s[i:j]); out.append(s[j:j+n]); i=j+n
        else: i+=1
    return '.'.join(out) if out else s

def types(path):
    d,secs = sections(path)
    va,size,off = secs['__swift5_types']
    res=[]
    def foff(a):
        for sn,(sva,ssz,soff) in secs.items():
            if sva <= a < sva+ssz: return soff+(a-sva)
        return None
    def r32(a):
        o=foff(a); return struct.unpack_from('<i',d,o)[0] if o is not None else 0
    def cstr(a):
        o=foff(a)
        if o is None: return None
        e=d.find(b'\x00',o); return d[o:e].decode('utf-8','replace')
    for k in range(size//4):
        ent=va+k*4
        desc=ent+r32(ent)
        nm=cstr(desc+8+r32(desc+8))
        if nm: res.append(human(nm))
    return res

for name in ('_SonicKit_MusicKit','MediaPlaybackCore','SonicKit','MusicUnderstanding'):
    p=os.path.join(BASE,name)
    d,secs=sections(p)
    print('##',name,'sections',len(secs))
    if '__swift5_reflstr' in secs:
        strs=dump_strings(d,secs['__swift5_reflstr'])
        open(os.path.join(BASE,name+'.reflstr.txt'),'w').write('\n'.join(strs))
        print('  reflstr strings', len(strs))
    if '__oslogstring' in secs:
        strs=dump_strings(d,secs['__oslogstring'])
        open(os.path.join(BASE,name+'.oslog.txt'),'w').write('\n'.join(strs))
        print('  oslog strings', len(strs))
    ts=types(p)
    open(os.path.join(BASE,name+'.types.txt'),'w').write('\n'.join(sorted(set(ts))))
    print('  types', len(set(ts)))
