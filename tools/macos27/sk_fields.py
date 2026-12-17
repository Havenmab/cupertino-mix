import struct, glob, os
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
VA = 0x2b5db7000
for p in sorted(glob.glob(D + 'dyld_shared_cache_arm64e*')):
    name = os.path.basename(p)
    if name.endswith('.dyldlinkedit'):
        continue
    with open(p, 'rb') as f:
        hd = f.read(0x400)
    if hd[:16] != b'dyld_v1  arm64e\x00':
        continue
    mo, mc = struct.unpack_from('<II', hd, 0x10)
    found = False
    for i in range(mc):
        a, sz, fo = struct.unpack_from('<QQQ', hd, mo + i * 32)
        if a <= VA < a + sz:
            base, file = a, fo
            path = p
            found = True
            break
    if found:
        break
f = open(path, 'rb')
def rd(va, n):
    f.seek(va - base + file)
    return f.read(n)
def rd32(va):
    return struct.unpack('<i', rd(va, 4))[0]
def rd16(va):
    return struct.unpack('<H', rd(va, 2))[0]
def cstr(va):
    f.seek(va - base + file)
    b = f.read(300)
    e = b.find(b'\x00')
    return b[:e].decode('latin1')
TYPES = (0x2b5f4efbc, 0x7bc)
REFL = (0x2b5f4aec0, 0x40fc)
types = rd(TYPES[0], TYPES[1])
desc = {}
for o in range(0, len(types) - 3, 4):
    rel = struct.unpack_from('<i', types, o)[0]
    cd = TYPES[0] + o + rel
    flags = struct.unpack('<I', rd(cd, 4))[0]
    kind = flags & 0x1f
    prel = rd32(cd + 4)
    parent = cd + 4 + prel if prel else 0
    nrel = rd32(cd + 8)
    nm = cstr(cd + 8 + nrel)
    desc[cd] = (flags, kind, parent, nm)
def fullname(cd):
    parts = []
    seen = 0
    while cd and seen < 8:
        if cd not in desc:
            parts.append('?%x' % cd)
            break
        flags, kind, parent, nm = desc[cd]
        parts.append(nm)
        cd = parent if parent else 0
        seen += 1
    return '.'.join(reversed(parts))
keys = ('Automation', 'SteppedSchedule.Continuous', 'ContinuousSchedule', 'SteppedSchedule', 'StylingPlacementPair', 'TransitionTimeMap', 'StepTransitionTimeCalculator', 'SongTime', 'StretchedSongTime', 'TransitionTime', 'AutomationEffectParameter', 'Placement', 'Schedule')
sel = [cd for cd in desc if any(k in fullname(cd) for k in keys)]
for cd in sorted(sel, key=fullname):
    flags, kind, parent, nm = desc[cd]
    fn = fullname(cd)
    # structs: fields relative pointer at cd+16 (kind 0/1?) ; try both 0x10 and 0x0c
    out = []
    for foff in (0x10, 0x0c):
        try:
            frel = rd32(cd + foff)
        except Exception:
            continue
        if frel == 0:
            continue
        fd = cd + foff + frel
        try:
            fk = rd16(fd + 8)
            frs = rd16(fd + 10)
            nf = struct.unpack('<I', rd(fd + 12, 4))[0]
        except Exception:
            continue
        if fk in (0, 1, 2, 3) and 0 < nf <= 40 and frs in (8, 12, 16):
            for j in range(nf):
                fr = fd + 16 + j * frs
                fl = struct.unpack('<I', rd(fr, 4))[0]
                trel = rd32(fr + 4)
                nrel = rd32(fr + 8)
                tname = cstr(fr + 4 + trel) if trel else '?'
                fname = cstr(fr + 8 + nrel) if nrel else '?'
                out.append((fl, fname, tname))
            break
    print('TYPE', fn, 'kind', kind, 'flags', hex(flags))
    for fl, fname, tname in out:
        print('    ', fname, ':', tname)
