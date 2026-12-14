import json, subprocess, struct, os, sys

j = json.load(open('/tmp/am.json'))
r = j['results'][0]
urls = r['screenshotUrls']

PNG_SIG = bytes([137, 80, 78, 71, 13, 10, 26, 10])

def dims(p):
    with open(p, 'rb') as f:
        d = f.read(33)
    if len(d) >= 24 and d[:8] == PNG_SIG:
        w, h = struct.unpack('>II', d[16:24])
        return w, h
    return None, None

for i, u in enumerate(urls, 1):
    base = u.rsplit('/', 1)[0]
    out = 'shot%d.png' % i
    chosen = None
    for size in ('1320x2868bb.png', '1290x2796bb.png', '1200x2600bb.png'):
        cand = base + '/' + size
        subprocess.run(['curl', '-sS', '-o', out, cand, '--max-time', '25'])
        w, h = dims(out)
        if w and w >= 1000:
            chosen = (size, w, h)
            break
    print(i, chosen, os.path.getsize(out) if os.path.exists(out) else None)
