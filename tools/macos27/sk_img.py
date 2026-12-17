import struct, glob, os, re, sys, mmap
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
# image list from main cache
h = open(D + 'dyld_shared_cache_arm64e', 'rb').read()
images_off, images_count = 0x2a8, 0x1013
images = []
for i in range(images_count):
    addr, mt, ino, po, pad = struct.unpack_from('<QQQII', h, images_off + i * 32)
    if po <= 0 or po >= len(h): continue
    end = h.find(b'\x00', po, po + 500)
    images.append((addr, h[po:end].decode('utf-8', 'replace')))
def find_image(suffix):
    for a, p in images:
        if p.endswith(suffix): return a, p
    return None
# subcache mappings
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
LINK = D + 'dyld_shared_cache_arm64e.81.dyldlinkedit'
lf = open(LINK, 'rb'); lm = mmap.mmap(lf.fileno(), 0, access=mmap.ACCESS_READ)
def rdlimg(va, n, base, file):
    for a, e, p, fo in caches:
        if a <= va < e:
            with open(p, 'rb') as f:
                f.seek(va - a + fo); return f.read(n)
    return b''
def parse_trie(data, base):
    def uleb(b, i):
        r = 0; s = 0
        while True:
            x = b[i]; i += 1; r |= (x & 0x7f) << s
            if not (x & 0x80): return r, i
            s += 7
    out = []
    def walk(i, prefix, depth=0):
        if i >= len(data) or depth > 80: return
        termSize, j = uleb(data, i)
        k = j
        if termSize:
            flags, k = uleb(data, k)
            if flags & 0x08:
                e = data.find(b'\x00', k); out.append((prefix, -1, flags)); k = e + 1
            else:
                addr, k = uleb(data, k); out.append((prefix, addr, flags))
        k = j + termSize
        n = data[k]; k += 1
        for _ in range(n):
            e = data.find(b'\x00', k); edge = data[k:e].decode('latin1'); k = e + 1
            child, k = uleb(data, k); walk(child, prefix + edge, depth + 1)
    walk(0, '')
    return out
for suffix in ('/SonicKit.framework/Versions/A/SonicKit', '/_SonicKit_MusicKit.framework/Versions/A/_SonicKit_MusicKit'):
    got = find_image(suffix)
    if not got:
        print('NOT FOUND', suffix); continue
    VA, path = got
    base = file = None
    mach = rdlimg(VA, 0x20, 0, 0)
    magic, cpt, cst, ft, ncmds, sizeofcmds, flags, res = struct.unpack_from('<IiiIIIII', mach, 0)
    cmds = rdlimg(VA + 0x20, sizeofcmds, 0, 0)
    off = 0; trie_off = size = None; nlist = None
    for i in range(ncmds):
        cmd, sz = struct.unpack_from('<II', cmds, off)
        if cmd == 0x80000033:
            trie_off, size = struct.unpack_from('<II', cmds, off + 8)
        if cmd == 0x2:
            nlist = struct.unpack_from('<IIII', cmds, off + 8)
        off += sz
    print('===', path, 'VA', hex(VA), 'trie', hex(trie_off) if trie_off else None, size, 'symtab', [hex(x) for x in nlist] if nlist else None)
    if trie_off:
        data = lm[trie_off: trie_off + size]
        trie = parse_trie(data, VA)
        print('  exports', len(trie))
        keys = ('Automation', 'TransitionStyle', 'Mapped', 'StyleCatalog', 'TransitionPlacement', 'SongTime', 'TransitionTime')
        sel = [(BASE_ := VA, a, n, f) for n, a, f in trie if any(k in n for k in keys)]
        for _, a, n, f in sorted(sel)[:40]:
            print('   ', hex(a), n[:170])
        globals()['trie_' + str(len(path))] = trie
