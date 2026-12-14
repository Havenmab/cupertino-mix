import struct, sys, os, mmap

CACHE = '/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
IDX = '/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-index.tsv'
OUTDIR = '/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-images'
os.makedirs(OUTDIR, exist_ok=True)

rows = [l.rstrip('\n').split('\t') for l in open(IDX)]

def carve(r):
    fn, off, ft, ident, vmaddr, vmsize = r[0], int(r[1]), int(r[2]), r[3], int(r[4]), int(r[5])
    base = vmaddr
    p = os.path.join(CACHE, fn)
    f = open(p, 'rb')
    mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    magic, cpu, sub, filetype, ncmds, sizeofcmds, flags, res = struct.unpack_from('<8I', mm, off)
    cmds_off = off + 32
    cmds = bytearray(mm[cmds_off:cmds_off + sizeofcmds])
    q = 0
    segs = []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', cmds, q)
        if cmd == 0x19:
            segname = bytes(cmds[q+8:q+24]).split(b'\x00')[0].decode('latin-1')
            vm, vs, fo, fs = struct.unpack_from('<4Q', cmds, q+24)
            nsects = struct.unpack_from('<I', cmds, q+64)[0]
            segs.append((q, segname, vm, vs, fo, fs, nsects))
        q += cmdsize
    span = max(vm + vs for _, _, vm, vs, _, _, _ in segs if _ != 0) if False else 0
    span = max((vm + vs - base) for _, sg, vm, vs, fo, fs, _ in segs if sg != '__LINKEDIT')
    buf = bytearray(span)
    for q0, sg, vm, vs, fo, fs, nsects in segs:
        if sg == '__LINKEDIT':
            continue
        data = mm[fo:fo + fs]
        start = vm - base
        buf[start:start + len(data)] = data
        struct.pack_into('<Q', cmds, q0 + 32, start)   # segment fileoff
        # patch section offsets
        sq = q0 + 72
        for _s in range(nsects):
            addr, size = struct.unpack_from('<2Q', cmds, sq + 32)
            struct.pack_into('<I', cmds, sq + 48, addr - base)
            sq += 80
    # neuter linkedit-referencing commands
    q = 0
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', cmds, q)
        if cmd in (0x2, 0x1d, 0x80000022, 0x22, 0x80000034, 0x26, 0x29, 0x80000033, 0x1e, 0x1f, 0x20, 0x21, 0x80000035):
            for i in range(8, cmdsize):
                cmds[q + i] = 0
        q += cmdsize
    buf[32:32 + sizeofcmds] = cmds
    name = ident.rsplit('/', 1)[-1].replace('.framework', '')
    out = os.path.join(OUTDIR, name)
    open(out, 'wb').write(bytes(buf))
    mm.close(); f.close()
    return out, len(buf)

targets = sys.argv[1:] or ['MediaPlaybackCore.framework/MediaPlaybackCore', 'SonicKit.framework/SonicKit',
                           '_SonicKit_MusicKit', 'MusicUnderstanding.framework/MusicUnderstanding']
for t in targets:
    hits = [r for r in rows if t in r[3]]
    if not hits:
        print('NO HIT', t); continue
    for r in hits:
        out, n = carve(r)
        print('%-58s -> %s (%d bytes)' % (r[3], os.path.basename(out), n))
