import re, subprocess, collections, glob, plistlib, os

APP = 'unpacked/Music.app'
MAIN = APP + '/Music'
FW = APP + '/Frameworks/MusicApplication.framework/MusicApplication'
BT = chr(96)

def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout

# ---- 1. ObjC class vocabulary from main binary ----
raw = sh("llvm-otool -v -s __TEXT __objc_classname '%s' 2>/dev/null" % MAIN)
classes = []
for line in raw.splitlines():
    p = line.split()
    if len(p) == 2 and p[1] != '__objc_classname':
        classes.append(p[1])
classes = sorted(set(classes))

DESIGN_RX = re.compile(r'(ViewController|View$|Cell|Bar|Button|Layout|Theme|Tint|Artwork|NowPlaying|MiniPlayer|TabBar|Lyric|Sheet|Overlay|Header|Footer|Banner|Card|Shelf|Grid|Swatch)')
design_classes = [c for c in classes if DESIGN_RX.search(c)]

# ---- 2. Asset names inside Assets.car ----
def asset_names(path):
    s = sh("strings -a '%s'" % path)
    out = set()
    for line in s.splitlines():
        line = line.strip()
        if not (3 <= len(line) <= 64):
            continue
        if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_@./ \-]*', line):
            continue
        if re.search(r'[A-Z]', line) or '/' in line or '.' in line:
            out.add(line)
    return sorted(out)

car1 = asset_names(APP + '/Assets.car')
car2 = asset_names(APP + '/MusicFoundation_MusicCore.bundle/Assets.car')

# ---- 3. CoreAnimation packages ----
anim = []
for f in sorted(glob.glob(APP + '/MusicFoundation_MusicCoreUI.bundle/*.caar')):
    d = plistlib.load(open(f, 'rb'))
    objs = d.get('$objects', [])
    strs = {o for o in objs if isinstance(o, str)}
    keypaths = sorted({o for o in strs if o in ('position','opacity','bounds','transform','contents','backgroundColor','path')})
    states = sorted({o for o in strs if re.fullmatch(r'(Variant[ABC]|State \d|Off|On Loop|Idle|Active)', o)})
    durs = sorted({round(o, 4) for o in objs if isinstance(o, (int, float)) and 0.02 <= o <= 5})
    anim.append((os.path.basename(f), len(objs), states, keypaths, durs[:8]))

L = []
L.append('# Apple Music (iOS 27.2) 结构 / 资源 / 动效 清单')
L.append('')
L.append('来源：上传的 ' + BT + 'Music.app.zip' + BT + '（94.6 MB，3626 个文件）。')
L.append('')
L.append('## 0. 二进制体检')
L.append('')
L.append('| 目标 | 大小 | CPU | 加密 | 本地符号 |')
L.append('|---|---|---|---|---|')
L.append('| Music（主） | 23.9 MB | arm64e | 无 LC_ENCRYPTION_INFO | 1（已剥离） |')
L.append('| Frameworks/MusicApplication | 34 MB | arm64e | 无 | 87,188（未剥离） |')
L.append('')
L.append('主二进制 import 符号 9,384 个、Swift 段完整（swift5_typeref / reflstr / fieldmd）。')
L.append('')
L.append('## 1. ObjC 类词表（共 ' + str(len(classes)) + '，其中设计相关 ' + str(len(design_classes)) + '）')
L.append('')
for c in design_classes[:45]:
    L.append('- ' + BT + c + BT)
L.append('')
L.append('## 2. 资源名（Assets.car）')
L.append('')
L.append('主包 ' + str(len(car1)) + ' 条，MusicCore.bundle ' + str(len(car2)) + ' 条。抽样：')
L.append('')
for n in car1[:40]:
    L.append('- ' + BT + n + BT)
L.append('')
L.append('## 3. Core Animation 动效包（MusicCoreUI.bundle/*.caar）')
L.append('')
L.append('| 包 | 对象数 | 状态 | 动画属性 | 时长样本 |')
L.append('|---|---|---|---|---|')
for name, n, states, kp, durs in anim:
    L.append('| ' + name + ' | ' + str(n) + ' | ' + (', '.join(states) or '-') + ' | ' + (', '.join(kp) or '-') + ' | ' + (', '.join(str(x) for x in durs) or '-') + ' |')
L.append('')

open('inventory.md', 'w').write('\n'.join(L))
print('classes', len(classes), 'design', len(design_classes))
print('assets', len(car1), len(car2))
for a in anim:
    print(a[0], a[1], a[2], a[3], a[4])
print('wrote inventory.md')
