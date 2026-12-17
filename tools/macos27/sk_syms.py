import mmap, struct
L = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e.81.dyldlinkedit'
f = open(L, 'rb')
m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
symoff, nsyms, stroff = 0x28e05380, 5343, 0x2a885070
out = []
for i in range(nsyms):
    strx, nt, ns, nd, nv = struct.unpack_from('<IBBHQ', m, symoff + i * 16)
    if strx == 0:
        continue
    e = m.find(b'\x00', stroff + strx, stroff + strx + 400)
    nm = m[stroff + strx:e].decode('latin1')
    out.append((nv, nt, nm))
out.sort()
with open('/tmp/sk_syms.txt', 'w') as w:
    for nv, nt, nm in out:
        w.write('%016x\t%02x\t%s\n' % (nv, nt, nm))
print('total', len(out))
keys = ('Automation', 'SongSchedule', 'SteppedSchedule', 'ContinuousSchedule', 'TransitionTimeMap', 'StepTime', 'TimeCalculator', 'Mapped', 'Placement', 'TransitionPlacement', 'StyleDef', 'AutomationEffect', 'TransitionTime', 'SongTime', 'PlaybackTime', 'Stretched')
for nv, nt, nm in out:
    if any(k in nm for k in keys):
        print('%016x %02x %s' % (nv, nt, nm[:170]))
