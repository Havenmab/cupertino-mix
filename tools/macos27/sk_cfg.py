import struct, glob, os, re
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
VA = 0x2b5db7000
caches = []
for p in sorted(glob.glob(D + 'dyld_shared_cache_arm64e*')):
    nm = os.path.basename(p)
    if nm.endswith('.dyldlinkedit'): continue
    with open(p, 'rb') as f: hd = f.read(0x400)
    if hd[:16] != b'dyld_v1  arm64e\x00': continue
    mo, mc = struct.unpack_from('<II', hd, 0x10)
    for i in range(mc):
        a, sz, fo = struct.unpack_from('<QQQ', hd, mo + i * 32)
        caches.append((a, a + sz, p, fo))
def rdva(va, n):
    for a, e, p, fo in caches:
        if a <= va < e:
            with open(p, 'rb') as f:
                f.seek(va - a + fo); return f.read(n)
    return b''
def rd32(va): return struct.unpack('<i', rdva(va, 4))[0]
def rd16(va): return struct.unpack('<H', rdva(va, 2))[0]
def cstr(va):
    b = rdva(va, 300); e = b.find(b'\x00'); return b[:e].decode('latin1', 'replace')
TYPES = (0x2b5f4efbc, 0x7bc)
types = rdva(TYPES[0], TYPES[1])
desc = {}
for o in range(0, len(types) - 3, 4):
    rel = struct.unpack_from('<i', types, o)[0]
    cd = TYPES[0] + o + rel
    flags = struct.unpack('<I', rdva(cd, 4))[0]
    prel = rd32(cd + 4); parent = cd + 4 + prel if prel else 0
    nrel = rd32(cd + 8); nm = cstr(cd + 8 + nrel)
    desc[cd] = (flags, parent, nm)
def fullname(cd):
    parts = []; seen = 0
    while cd and seen < 8:
        if cd not in desc: parts.append('?%x' % cd); break
        flags, parent, nm = desc[cd]; parts.append(nm); cd = parent if parent else 0; seen += 1
    return '.'.join(reversed(parts))
keys = ('Configuration', 'SchedulingPolicy', 'TimeStretch', 'PlaybackTimeCalculator', 'Synchronized', 'StepTransitionTimeCalculator', 'PlaybackAlignment')
for cd in sorted(desc, key=fullname):
    fn = fullname(cd)
    if not any(k in fn for k in keys): continue
    flags, parent, nm = desc[cd]
    fields = []
    for foff in (0x10, 0x0c):
        frel = rd32(cd + foff)
        if frel == 0: continue
        fd = cd + foff + frel
        fk = rd16(fd + 8); frs = rd16(fd + 10); nf = struct.unpack('<I', rdva(fd + 12, 4))[0]
        if fk in (0, 1, 2, 3) and 0 < nf <= 40 and frs in (8, 12, 16):
            for j in range(nf):
                fr = fd + 16 + j * frs
                trel = rd32(fr + 4); nrel = rd32(fr + 8)
                tn = cstr(fr + 4 + trel) if trel else '?'
                fnn = cstr(fr + 8 + nrel) if nrel else '?'
                fields.append((fnn, tn))
            break
    print('TYPE', fn)
    for fnn, tn in fields: print('    ', fnn, ':', tn[:80])
# dump Configuration default data
b = rdva(0x2b5f33f98, 64)
print('Config.default raw', b.hex())
