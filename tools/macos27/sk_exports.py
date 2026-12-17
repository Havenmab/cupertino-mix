import struct, glob, os
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
VA = 0x2b5db7000
path = None
for p in sorted(glob.glob(D + 'dyld_shared_cache_arm64e*')):
    name = os.path.basename(p)
    if name.endswith('.dyldlinkedit'):
        continue
    with open(p, 'rb') as f:
        hd = f.read(0x400)
    if hd[:16] != b'dyld_v1  arm64e\x00':
        continue
    mo, mc = struct.unpack_from('<II', hd, 0x10)
    for i in range(mc):
        a, sz, fo = struct.unpack_from('<QQQ', hd, mo + i * 32)
        if a <= VA < a + sz:
            base, file = a, fo
            path = p
            break
    if path:
        break
print('cache', os.path.basename(path))
f = open(path, 'rb')
def rd(va, n):
    f.seek(va - base + file)
    return f.read(n)
mach = rd(VA, 0x20)
magic, cpt, cst, ft, ncmds, sizeofcmds, flags, res = struct.unpack_from('<IiiIIIII', mach, 0)
cmds = rd(VA + 0x20, sizeofcmds)
off = 0
exp = None
for i in range(ncmds):
    cmd, sz = struct.unpack_from('<II', cmds, off)
    if cmd == 0x80000033:
        exp = struct.unpack_from('<II', cmds, off + 8)
    off += sz
print('EXPORTS_TRIE', exp)
doff, dsize = exp
trie = rd(VA + doff, dsize)
def uleb(b, i):
    r = 0
    s = 0
    while True:
        x = b[i]
        i += 1
        r |= (x & 0x7f) << s
        if not x & 0x80:
            return r, i
        s += 7
out = []
def walk(i, prefix):
    if i >= len(trie):
        return
    term, i = uleb(trie, i)
    if term:
        flags, i = uleb(trie, i)
        if flags & 0x08:
            raise RuntimeError('reexport')
        addr, i = uleb(trie, i)
        out.append((prefix, addr, flags))
    n = trie[i]
    i += 1
    for _ in range(n):
        e = trie.find(b'\x00', i)
        edge = trie[i:e].decode('latin1')
        i = e + 1
        child, i = uleb(trie, i)
        walk(child, prefix + edge)
try:
    walk(0, '')
except Exception as ex:
    print('walk stopped:', ex, 'partial', len(out))
print('exports', len(out))
keys = ('Automation', 'TransitionPlacement', 'SongTime', 'TransitionTime', 'TimeMap', 'StylingPlacement', 'Schedule', 'TransitionPlanner', 'Placement', 'Mapped')
sel = [(n, a, fl) for n, a, fl in out if any(k in n for k in keys)]
print('selected', len(sel))
for n, a, fl in sorted(sel)[:160]:
    print(hex(a), hex(fl), n)
