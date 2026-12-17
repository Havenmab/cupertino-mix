import struct, mmap, glob, os, bisect
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
LINK = D + 'dyld_shared_cache_arm64e.81.dyldlinkedit'
lf = open(LINK, 'rb'); lm = mmap.mmap(lf.fileno(), 0, access=mmap.ACCESS_READ)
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
TEXT_VA = 0x2b5db8c38
text = open('/tmp/sk_text.bin', 'rb').read()
fs = lm[0xf0993e8: 0xf0993e8 + 0x3a00]
starts = []; cur = 0x2b5db7000; i = 0
while i < len(fs):
    v, j = 0, 0
    while True:
        x = fs[i]; i += 1; v |= (x & 0x7f) << j
        if not (x & 0x80): break
        j += 7
    if v == 0: break
    cur += v; starts.append(cur)
def fnrange(addr):
    k = bisect.bisect_right(starts, addr) - 1
    if k < 0: return None
    return starts[k], (starts[k+1] if k+1 < len(starts) else starts[k] + 0x400)
def scan(target):
    hits = []
    n = len(text) // 4
    for idx in range(n - 4):
        w = struct.unpack_from('<I', text, idx * 4)[0]
        if (w & 0x9f000000) != 0x90000000: continue
        pc = TEXT_VA + idx * 4
        immlo = (w >> 29) & 3; immhi = (w >> 5) & 0x7ffff
        imm = (immhi << 2) | immlo
        if imm & (1 << 20): imm -= (1 << 21)
        page = (pc & ~0xfff) + (imm << 12)
        rd = w & 0x1f
        for k in range(1, 5):
            if idx + k >= n: break
            w2 = struct.unpack_from('<I', text, (idx + k) * 4)[0]
            if (w2 & 0xff800000) == 0x91000000 and ((w2 >> 5) & 0x1f) == rd:
                tgt = page + ((w2 >> 10) & 0xfff)
                if tgt == target: hits.append((pc, fnrange(pc)))
                break
        continue
    return hits
targets = {'MappedAutomation': 0x2b5f5af30, 'offsetInSeconds': 0x2b5f58e40, 'relative': 0x2b5f58e37, 'styleParameterID': 0x2b5f59860, 'defaultTime': 0x2b5f4e084}
for name, va in targets.items():
    hits = scan(va) if va else []
    print('===', name, hex(va) if va else None, 'refs', len(hits))
    seen = set()
    for pc, r in hits[:15]:
        key = r[0] if r else None
        print('   at %x  fn=%s..%s%s' % (pc, hex(r[0]) if r else '-', hex(r[1]) if r else '-', '' if key not in seen else ' (same)'))
        seen.add(key)
