import struct, mmap, glob, os, bisect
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
    return starts[k] if k >= 0 else None
n = len(text) // 4
allcalls = []
for idx in range(n):
    w = struct.unpack_from('<I', text, idx * 4)[0]
    if (w & 0xfc000000) != 0x94000000: continue
    pc = TEXT_VA + idx * 4
    imm = w & 0x03ffffff
    if imm & 0x02000000: imm -= 0x04000000
    tgt = pc + (imm << 2)
    if 0x2b5db8c38 <= tgt < 0x2b5f1ef0c:
        allcalls.append((func_of(pc), tgt, pc))
def callers_of_fn(fn):
    return [(pc, func_of(pc)) for cf, tgt, pc in allcalls if tgt == fn]
cur_fn = 0x2b5e7d5ac
for level in range(5):
    cs = callers_of_fn(cur_fn)
    names = []
    for pc, f in cs:
        nm = exports.get(f)
        names.append((f, nm, pc))
    print('level', level, 'target fn', hex(cur_fn), 'genuine callers', len(names))
    for f, nm, pc in names[:10]:
        print('   caller fn %s  at %x  %s' % (hex(f), pc, (nm or 'INTERNAL')[:170]))
    if not names: break
    # prefer a caller with a name, else first
    named = [x for x in names if x[1]]
    cur_fn = (named[0][0] if named else names[0][0])
    if named:
        print('  -> following named caller', named[0][1][:120]); break
