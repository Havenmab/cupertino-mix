import re, struct, glob, os, json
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
def decstr(b):
    w0 = struct.unpack_from('<Q', b, 0)[0]
    if b[7] & 0xf0 == 0xd0:
        cnt = w0 & 0xffffffff
        ptr = (struct.unpack_from('<Q', b, 8)[0] & 0x7fffffffffffffff) + 0x20
        return rdva(ptr, cnt + 1)[:cnt].decode('latin1', 'replace')
    last = b[15]
    if last & 0xf0 == 0xe0:
        return ''.join(chr(c) for c in b[:min(last & 0x0f, 15)])
    return '?'
props = {}
for line in open('/tmp/sk_exports.txt'):
    addr, fl, name = line.rstrip('\n').split('\t', 2)
    m = re.search(r'AutomationEffectParameterV([A-Za-z0-9_]+?)AE(vgZ|vau|vpZ)$', name)
    if m: props.setdefault(m.group(1), {})[m.group(2)] = BASE + int(addr, 16)
rows = []
for k in sorted(props):
    vp = props[k].get('vpZ')
    if not vp: continue
    b = rdva(vp, 56)
    rows.append((k, decstr(b[0:16]), struct.unpack_from('<dd', b, 16), struct.unpack_from('<d', b, 32)[0], decstr(b[40:56])))
by_style = {}
for k, eid, rng, dflt, sid in rows:
    if sid and sid != '?':
        by_style[sid] = (eid, rng, dflt)
with open('/tmp/aep_table.txt', 'w') as w:
    for k, eid, rng, dflt, sid in rows:
        w.write('%s\t%s\t%g\t%g\t%g\t%s\n' % (k, eid, rng[0], rng[1], dflt, sid))
styles = json.load(open('/home/ubuntu/DSH-Workspace/am-client/am-client/app/src/main/assets/automix/TransitionStyles.json'))
usage = {}; vals = {}
for s in styles:
    for lane in ('outgoing','incoming'):
        for ins in s['instructions'][lane]:
            for a in ins.get('automations',[]):
                pid = a['parameterId']
                usage.setdefault(pid, set()).add(s['id'])
                for key in ('startValue','endValue'):
                    v = a.get(key)
                    if isinstance(v, dict) and 'default' in v:
                        vals.setdefault(pid, []).append(float(v['default']))
print('styleParam -> effectParam range default | style values | styles')
for pid in sorted(usage):
    info = by_style.get(pid)
    if not info:
        print('%-36s -> NONE' % pid); continue
    eid, rng, dflt = info
    vs = vals.get(pid, [])
    lo = min(vs) if vs else None; hi = max(vs) if vs else None
    flag = ' <-- OUT OF RANGE' if (vs and (lo < rng[0] - 1e-6 or hi > rng[1] + 1e-6)) else ''
    print('%-36s -> %-6s [%g, %g] d=%g | vals=[%s..%s] | %s%s' % (pid, eid, rng[0], rng[1], dflt, lo, hi, sorted(usage[pid]), flag))
print()
print('effect params without a style id:')
for k, eid, rng, dflt, sid in rows:
    if not sid or sid == '?':
        print('  %-6s [%g, %g] d=%g  (%s)' % (eid, rng[0], rng[1], dflt, k))
