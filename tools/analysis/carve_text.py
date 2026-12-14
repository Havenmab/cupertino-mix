import struct, sys, os, mmap

CACHE = '/home/ubuntu/ios27.2/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld'
IDX = '/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-index.tsv'
OUTDIR = '/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text'
os.makedirs(OUTDIR, exist_ok=True)
rows = [l.rstrip('\n').split('\t') for l in open(IDX)]

def build(r):
    fn, off, ident, base = r[0], int(r[1]), r[3], int(r[4])
    p = os.path.join(CACHE, fn)
    f = open(p, 'rb'); mm = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
    magic, cpu, sub, ftype, ncmds, sizeofcmds, flags, res = struct.unpack_from('<8I', mm, off)
    q = off + 32
    text = None
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', mm, q)
        if cmd == 0x19:
            segname = mm[q+8:q+24].split(b'\x00')[0].decode('latin-1')
            if segname == '__TEXT':
                vm, vs, fo, fs = struct.unpack_from('<4Q', mm, q+24)
                nsects = struct.unpack_from('<I', mm, q+64)[0]
                sects = []
                sq = q + 72
                for _s in range(nsects):
                    sn = mm[sq:sq+16].split(b'\x00')[0].decode('latin-1')
                    sg = mm[sq+16:sq+32].split(b'\x00')[0].decode('latin-1')
                    addr, size = struct.unpack_from('<2Q', mm, sq+32)
                    soff, align, reloff, nreloc, sflags = struct.unpack_from('<5I', mm, sq+48)
                    sects.append((sn, sg, addr, size, sflags))
                    sq += 80
                text = (vm, vs, fo, fs, sects)
        q += cmdsize
    if not text:
        raise SystemExit('no __TEXT in ' + ident)
    vm, vs, fo, fs, sects = text
    data = mm[fo:fo+fs]
    nsects = len(sects)
    idname = ident.encode() + b'\x00'
    idsize = (24 + len(idname) + 7) & ~7
    sizeofcmds = 72 + 80*nsects + idsize
    hdr = struct.pack('<8I', 0xfeedfacf, cpu, sub, ftype, 2, sizeofcmds, flags, 0)
    seg = bytearray(72)
    struct.pack_into('<II', seg, 0, 0x19, 72 + 80*nsects)
    seg[8:24] = b'__TEXT'.ljust(16, b'\x00')
    head = 32 + sizeofcmds
    struct.pack_into('<4Q', seg, 24, vm, len(data), head, len(data))
    struct.pack_into('<4I', seg, 56, 5, 5, nsects, 0)
    out = bytearray(hdr + seg)
    for sn, sg, addr, size, sflags in sects:
        s = bytearray(80)
        s[0:16] = sn.encode()[:16].ljust(16, b'\x00')
        s[16:32] = sg.encode()[:16].ljust(16, b'\x00')
        struct.pack_into('<2Q', s, 32, addr, size)
        struct.pack_into('<I', s, 48, (head + (addr - vm)) if (sflags & 0xff) != 1 else 0)
        struct.pack_into('<I', s, 52, 0)
        struct.pack_into('<3I', s, 56, 0, 0, sflags)
        out += s
    idcmd = bytearray(idsize)
    struct.pack_into('<II', idcmd, 0, 0xd, idsize)
    struct.pack_into('<I', idcmd, 8, 24)
    idcmd[24:24 + len(idname)] = idname
    out += idcmd
    out += data
    name = ident.rsplit('/', 1)[-1]
    path = os.path.join(OUTDIR, name)
    open(path, 'wb').write(bytes(out))
    mm.close(); f.close()
    return path, len(out), nsects

for t in sys.argv[1:]:
    for r in [r for r in rows if t in r[3]]:
        path, n, ns = build(r)
        print('%-56s -> %-24s %8d bytes, %d sections' % (r[3], os.path.basename(path), n, ns))
