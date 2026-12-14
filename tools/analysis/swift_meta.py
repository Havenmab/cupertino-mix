import struct, sys, os

BASE = '/home/ubuntu/Documents/deepseek-harness/default-workspace/cache-text'
D = SECTS = None

def load(path):
    global D, SECTS
    D = open(path, 'rb').read()
    magic, cpu, sub, ftype, ncmds, sizeofcmds, flags, res = struct.unpack_from('<8I', D, 0)
    q = 32
    SECTS = []
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', D, q)
        if cmd == 0x19:
            nsects = struct.unpack_from('<I', D, q+64)[0]
            sq = q + 72
            for _s in range(nsects):
                sn = D[sq:sq+16].split(b'\x00')[0].decode()
                addr, size = struct.unpack_from('<2Q', D, sq+32)
                off = struct.unpack_from('<I', D, sq+48)[0]
                SECTS.append((sn, addr, size, off))
                sq += 80
        q += cmdsize

def foff(addr):
    for sn, va, size, off in SECTS:
        if va <= addr < va + size:
            return off + (addr - va)
    return None

def rd_i32(addr):
    o = foff(addr)
    return struct.unpack_from('<i', D, o)[0] if o is not None else 0

def rd_u16(addr):
    o = foff(addr)
    return struct.unpack_from('<H', D, o)[0] if o is not None else 0

def rd_u32(addr):
    o = foff(addr)
    return struct.unpack_from('<I', D, o)[0] if o is not None else 0

def rel(addr):
    return addr + rd_i32(addr)

def cstr(addr):
    o = foff(addr)
    if o is None: return None
    e = D.find(b'\x00', o)
    return D[o:e].decode('utf-8', 'replace')

def human(s):
    if not s: return s
    out, i = [], 2 if s.startswith('$s') else 0
    while i < len(s):
        j = i
        while j < len(s) and s[j].isdigit():
            j += 1
        if j > i:
            n = int(s[i:j]); out.append(s[j:j+n]); i = j + n
        else:
            i += 1
    return '.'.join(out) if out else s

def fielddesc(addr):
    # returns list of (name, type)
    nf = rd_u32(addr + 12)
    if not (0 < nf < 400): return None
    res = []
    for i in range(nf):
        rec = addr + 16 + i * 12
        name = cstr(rel(rec))
        typ = cstr(rel(rec + 4))
        if name is None or typ is None: return None
        res.append((name, typ))
    return res

def main(path, wants):
    load(path)
    sec = [s for s in SECTS if s[0] == '__swift5_types'][0]
    sn, va, size, off = sec
    n = size // 4
    print('entries', n)
    hits = 0
    for k in range(n):
        desc = rel(va + k * 4)
        flags = rd_u32(desc)
        kind = flags & 0x1F
        name = cstr(rel(desc + 8))
        if not name: continue
        h = human(name)
        if wants and not any(w.lower() in h.lower() for w in wants):
            continue
        hits += 1
        print('--- kind=%d %s' % (kind, h))
        got = None
        for fo in (12, 16, 20):
            fd = rel(desc + fo)
            fields = fielddesc(fd)
            if fields:
                got = fields; break
        if got:
            for fname, ftyp in got:
                print('      %-30s %s' % (fname, human(ftyp)))
        else:
            print('      (no fields)')
    print('hits', hits)

if __name__ == '__main__':
    main(os.path.join(BASE, '_SonicKit_MusicKit'), sys.argv[1:] or ['TransitionPlanner'])
