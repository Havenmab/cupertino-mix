import struct, sys, os

CACHE = '/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
rows = [l.rstrip('\n').split('\t') for l in open('/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-index.tsv')]

def find(sub):
    return [r for r in rows if sub in r[3]]

def layout(r):
    fn, off, ft, ident, vmaddr, vmsize = r[0], int(r[1]), r[2], r[3], int(r[4]), int(r[5])
    p = os.path.join(CACHE, fn)
    with open(p, 'rb') as f:
        f.seek(off)
        hdr = f.read(32)
        magic, cpu, sub, filetype, ncmds, sizeofcmds, flags, res = struct.unpack('<8I', hdr)
        cmds = f.read(sizeofcmds)
    q = 0
    segs = []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', cmds, q)
        if cmd == 0x19:
            segname = cmds[q+8:q+24].split(b'\x00')[0].decode()
            vm, vs, fo, fs = struct.unpack_from('<4Q', cmds, q+24)
            nsects = struct.unpack_from('<I', cmds, q+64)[0]
            segs.append((segname, vm, vs, fo, fs, nsects))
        q += cmdsize
    print('##', ident, '|', fn, hex(off), '| vmsize', vmsize)
    for s in segs:
        print('   %-14s vmaddr=%x vmsize=%x fileoff=%x filesize=%x sects=%d' % s)
    return segs

for sub in ('MediaPlaybackCore.framework/MediaPlaybackCore', 'SonicKit'):
    for r in find(sub):
        layout(r)
