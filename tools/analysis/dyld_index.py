import os, re, struct, sys, mmap

CACHE = '/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
MAGIC = b'\xcf\xfa\xed\xfe'
OUT = '/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-index.tsv'

def parse(mm, off):
    if off + 32 > len(mm):
        return None
    magic, cputype, cpusub, filetype, ncmds, sizeofcmds, flags, res = struct.unpack_from('<8I', mm, off)
    if not (0 < ncmds < 3000) or not (0 < sizeofcmds < 400000) or off + 32 + sizeofcmds > len(mm):
        return None
    p = off + 32
    end = p + sizeofcmds
    idname = None
    text = None
    for _ in range(ncmds):
        if p + 8 > end:
            return None
        cmd, cmdsize = struct.unpack_from('<II', mm, p)
        if cmdsize < 8 or p + cmdsize > end:
            return None
        if cmd == 0xd:
            o = struct.unpack_from('<I', mm, p + 8)[0]
            s = mm[p + o:p + cmdsize].split(b'\x00')[0]
            idname = s.decode('utf-8', 'replace')
        elif cmd == 0x19:
            segname = mm[p + 8:p + 24].split(b'\x00')[0]
            if segname == b'__TEXT':
                vmaddr, vmsize, fileoff, filesize = struct.unpack_from('<4Q', mm, p + 24)
                text = (vmaddr, vmsize, fileoff, filesize)
        p += cmdsize
    if text is None:
        return None
    return (os.path.basename(CACHE + '/') if False else '', off, cputype, filetype, idname, text[0], text[1])

rows = []
files = sorted(f for f in os.listdir(CACHE) if f.startswith('dyld_shared_cache'))
for fn in files:
    path = os.path.join(CACHE, fn)
    with open(path, 'rb') as f:
        mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
        n = 0
        i = 0
        while True:
            i = mm.find(MAGIC, i)
            if i < 0:
                break
            r = parse(mm, i)
            if r:
                rows.append((fn, i, r[3], r[4], r[5], r[6]))
                n += 1
            i += 4
        mm.close()
    print('%-46s %d' % (fn, n), flush=True)

with open(OUT, 'w') as f:
    for fn, off, filetype, idname, vmaddr, vmsize in rows:
        f.write('%s\t%d\t%d\t%s\t%d\t%d\n' % (fn, off, filetype, idname or '-', vmaddr, vmsize))
print('TOTAL', len(rows))
for r in rows:
    if r[3] and re.search(r'MediaPlaybackCore|MusicUnderstanding|MediaPlayer\.|MusicKit|MediaCoreUI', r[3]):
        print('HIT', r[0], hex(r[1]) if isinstance(r[1], int) else r[1], r[3], r[4], r[5])
