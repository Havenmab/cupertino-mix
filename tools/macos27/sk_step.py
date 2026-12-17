import struct, glob, os, re
D = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/'
BASE = 0x2b5db7000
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
# static values: defaultStepDuration @ 0x2b5f396a8, validStepDurationRange @ 0x2b5f39698
print('validStepDurationRange raw', rdva(0x2b5f39698, 16).hex(), struct.unpack('<dd', rdva(0x2b5f39698, 16)))
print('defaultStepDuration raw', rdva(0x2b5f396a8, 8).hex(), struct.unpack('<d', rdva(0x2b5f396a8, 8)))
# TransitionPlanner non-codable functions
rows = []
for line in open('/tmp/sk_exports.txt'):
    addr, fl, name = line.rstrip('\n').split('\t', 2)
    if name.startswith('_$s015_SonicKit_MusicB9_Packages17TransitionPlannerV') or name.startswith('_$s015_SonicKit_MusicB9_Packages17TransitionPlannerV13ConfigurationV'):
        if re.search(r'(Mn|N|Ma|Mc|pMV|vpMV|SEAAMc|SQAAMc|SeAAMc|SHAASQ)$', name): continue
        rows.append((int(addr, 16), name))
print('planner funcs', len(rows))
for a, name in sorted(rows):
    print('%x' % (BASE + a), name.replace('_$s015_SonicKit_MusicB9_Packages', '')[:200])
