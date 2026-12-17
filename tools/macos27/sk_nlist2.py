import mmap, struct, re, collections
L = '/home/ubuntu/macos27.2.1/System/Volumes/Preboot/Cryptexes/OS/System/Library/dyld/dyld_shared_cache_arm64e.81.dyldlinkedit'
f = open(L, 'rb'); m = mmap.mmap(f.fileno(), 0, access=mmap.ACCESS_READ)
symoff, nsyms, stroff = 0x28e05380, 5343, 0x2a885070
names = []
for i in range(nsyms):
    strx, nt, ns, nd, nv = struct.unpack_from('<IBBHQ', m, symoff + i * 16)
    if strx == 0: continue
    e = m.find(b'\x00', stroff + strx, stroff + strx + 300)
    names.append((nv, nt, m[stroff + strx:e].decode('latin1')))
cnt = collections.Counter()
for nv, nt, nm in names:
    if nm.startswith('_symbolic'): cnt['symbolic'] += 1
    elif nm.startswith('_type_layout_string'): cnt['type_layout'] += 1
    elif nm.startswith('_associated conformance'): cnt['assoc'] += 1
    elif nm.startswith('_OUTLINED_FUNCTION'): cnt['outlined'] += 1
    elif nm.startswith('___swift'): cnt['swift_thunk'] += 1
    elif nm.startswith('_$s'): cnt['mangled'] += 1
    elif nm.startswith('_$'): cnt['other_mangled'] += 1
    else: cnt['other'] += 1
print(cnt)
samples = [nm for nv, nt, nm in names if not nm.startswith('_symbolic') and not nm.startswith('_type_layout_string') and not nm.startswith('_associated conformance') and not nm.startswith('_OUTLINED_FUNCTION') and not nm.startswith('___swift')]
print('samples', len(samples))
for s in samples[:60]: print('  ', s[:150])
