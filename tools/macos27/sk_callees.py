import struct, mmap, glob, os, bisect, collections
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
BASE = 0x2b5db7000
TEXT_VA = 0x2b5db8c38
text = open('/tmp/sk_text.bin', 'rb').read()
LINK = D + 'dyld_shared_cache_arm64e.81.dyldlinkedit'
lf = open(LINK, 'rb'); lm = mmap.mmap(lf.fileno(), 0, access=mmap.ACCESS_READ)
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
exports = {}
for line in open('/tmp/sk_exports.txt'):
    addr, fl, name = line.rstrip('\n').split('\t', 2)
    exports[BASE + int(addr, 16)] = name
def func_of(addr):
    k = bisect.bisect_right(starts, addr) - 1
    return starts[k], (starts[k+1] if k+1 < len(starts) else starts[-1] + 0x100) if k >= 0 else (None, None)
def callees(fn):
    s, e = func_of(fn)
    out = collections.Counter(); callsites = collections.defaultdict(list)
    for va in range(max(s, TEXT_VA), e, 4):
        w = struct.unpack_from('<I', text, va - TEXT_VA)[0]
        if (w & 0xfc000000) != 0x94000000: continue
        imm = w & 0x03ffffff
        if imm & 0x02000000: imm -= 0x04000000
        tgt = va + (imm << 2)
        out[tgt] += 1; callsites[tgt].append(va)
    return out, callsites
for fn in (0x2b5efa010, 0x2b5ef70fc, 0x2b5e7eb7c):
    s, e = func_of(fn)
    c, cs = callees(fn)
    print('=== fn %x..%x size=%d callees=%d' % (s, e, e - s, len(c)))
    named = [(tgt, n) for tgt, n in c.items() if tgt in exports]
    for tgt, n in sorted(named, key=lambda x: -x[1]):
        print('   %4d  %s  %s' % (n, hex(tgt), exports[tgt][:150]))
    internal = [(tgt, n) for tgt, n in c.items() if tgt not in exports]
    print('   internal callees:', len(internal), ' (top by count)')
    for tgt, n in sorted(internal, key=lambda x: -x[1])[:12]:
        fs2, fe2 = func_of(tgt)
        print('      %4d  %s  size=%d' % (n, hex(tgt), (fe2 - fs2) if fs2 else 0))
