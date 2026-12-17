import mmap, struct
L = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e.81.dyldlinkedit'
f = open(L, 'rb')
m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
doff, dsize = 0x1722be10, 0x19cc8
trie = m[doff: doff + dsize]
print('trie head', trie[:24])
def uleb(b, i):
    r = 0; s = 0
    while True:
        x = b[i]; i += 1
        r |= (x & 0x7f) << s
        if not (x & 0x80): return r, i
        s += 7
out = []
def walk(i, prefix, depth=0):
    if i >= len(trie) or depth > 80:
        return
    termSize, j = uleb(trie, i)
    k = j
    if termSize:
        flags, k = uleb(trie, k)
        if flags & 0x08:
            e = trie.find(b'\x00', k)
            imp = trie[k:e].decode('latin1')
            out.append((prefix, -1, flags))
        else:
            addr, k = uleb(trie, k)
            out.append((prefix, addr, flags))
    k = j + termSize
    n = trie[k]; k += 1
    for _ in range(n):
        e = trie.find(b'\x00', k)
        edge = trie[k:e].decode('latin1')
        k = e + 1
        child, k = uleb(trie, k)
        walk(child, prefix + edge, depth + 1)
walk(0, '')
print('exports', len(out))
keys = ('Automation', 'SteppedSchedule', 'SongSchedule', 'TimeCalculator', 'TimeMap', 'Mapped', 'Placement', 'TransitionStyle', 'TransitionTime', 'SongTime', 'TransitionV')
sel = [x for x in out if any(k in x[0] for k in keys)]
print('selected', len(sel))
for name, addr, flags in sorted(sel)[:150]:
    print(('%x' % addr if addr >= 0 else 'reexport'), hex(flags), name[:180])
with open('/tmp/sk_exports.txt', 'w') as w:
    for name, addr, flags in sorted(out):
        w.write('%x\t%x\t%s\n' % (addr, flags, name))
