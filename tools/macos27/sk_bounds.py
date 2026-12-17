import struct, mmap, bisect
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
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
for target in (0x2b5e7e67c, 0x2b5e7e898, 0x2b5e7e9a8, 0x2b5e7ea04, 0x2b5e7ea58, 0x2b5e7eac4, 0x2b5e7eb20, 0x2b5e7eb30, 0x2b5e7eb4c, 0x2b5e7eb5c, 0x2b5f1326c, 0x2b5efb7f4, 0x2b5efb7d4, 0x2b5efb708):
    k = bisect.bisect_right(starts, target) - 1
    s = starts[k]; e = starts[k+1] if k+1 < len(starts) else None
    print('%x -> fn %x..%x size=%d%s' % (target, s, e, e - s, '' if target == s else ' (NOT start)'))
