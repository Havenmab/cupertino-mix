#!/usr/bin/env bash
# 从你自己的 Apple ID 取 Apple Music 的 App Store 包并拆出设计资源
# 用法: ./get-ipa.sh            # 最新版
#       ./get-ipa.sh <version-id>   # 指定历史版本（先用 ipatool list-versions 查）
set -uo pipefail

BUNDLE="com.apple.Music"
OUT="${2:-./apple-music}"
VER="${1:-}"

say() { printf '\n\033[1m==> %s\033[0m\n' "$*"; }
die() { printf '\033[31m[x] %s\033[0m\n' "$*" >&2; exit 1; }

# plist 读取：macOS 用 plutil，其它平台回落到 python plistlib
dump_plist() { if command -v plutil >/dev/null; then plutil -p "$1"; else python3 -c 'import plistlib,sys,json;print(json.dumps(plistlib.load(open(sys.argv[1],"rb")),indent=2,default=str))' "$1"; fi; }
plist_get()  { if command -v plutil >/dev/null; then plutil -extract "$2" raw -o - "$1"; else python3 -c 'import plistlib,sys;d=plistlib.load(open(sys.argv[1],"rb"));print(d.get(sys.argv[2],""))' "$1" "$2"; fi; }

say "0/5 环境检查"
command -v ipatool >/dev/null || die "缺 ipatool：brew install ipatool（或 github.com/majd/ipatool/releases 下二进制）"
command -v unzip   >/dev/null || die "缺 unzip"
mkdir -p "$OUT"; OUT="$(cd "$OUT" && pwd)"

say "1/5 登录（首次会要 Apple ID 密码 + 双重认证验证码）"
ipatool auth info >/dev/null 2>&1 || ipatool auth login || die "登录失败"

say "2/5 下载 $BUNDLE ${VER:+(version $VER)}"
ARGS=(-b "$BUNDLE" --purchase --platform iphone -o "$OUT")
[ -n "$VER" ] && ARGS+=(--external-version-id "$VER")
ipatool download "${ARGS[@]}" || die "下载失败。常见原因见脚本末尾『排错』"
IPA=$(ls -t "$OUT"/*.ipa 2>/dev/null | head -1) || die "没找到 .ipa"
say "拿到: $IPA ($(du -h "$IPA" | cut -f1))"

say "3/5 解包"
rm -rf "$OUT/Payload"; unzip -q -o "$IPA" -d "$OUT"
APP=$(find "$OUT/Payload" -maxdepth 1 -name '*.app' | head -1) || die "Payload 里没有 .app"
echo "App bundle: $APP"

say "4/5 提取资源目录"
mkdir -p "$OUT/assets"
if command -v acextract >/dev/null; then
  acextract -i "$APP/Assets.car" -o "$OUT/assets" && echo "acextract 完成"
else
  echo "未装 acextract（github.com/bartoszj/acextract）。"
  echo "用 GUI 也行：把 $APP/Assets.car 拖进 Asset Catalog Tinkerer，全选导出。"
fi
cp -f "$APP/Assets.car" "$OUT/assets/" 2>/dev/null || true
dump_plist "$APP/Info.plist" > "$OUT/Info.plist.txt" 2>/dev/null || true

say "5/5 清单"
{
  echo "# $BUNDLE 提取清单"
  echo "ipa: $IPA  ($(du -h "$IPA" | cut -f1))"
  echo "version: $(plist_get "$APP/Info.plist" CFBundleShortVersionString 2>/dev/null || echo '?')"
  echo
  echo "## 本地化目录"; ls -d "$APP"/*.lproj 2>/dev/null | xargs -n1 basename
  echo
  echo "## 资源与体积"
  du -sh "$APP/Assets.car" 2>/dev/null
  find "$APP" -name '*.car' -o -name '*.pdf' -o -name '*.ttf' -o -name '*.otf' 2>/dev/null | head -40
  echo
  echo "## assets/ 下文件数"; find "$OUT/assets" -type f 2>/dev/null | wc -l
} | tee "$OUT/inventory.txt"

say "完成"
echo "资源:     $OUT/assets/"
echo "清单:     $OUT/inventory.txt"
echo "Info:     $OUT/Info.plist.txt"
cat <<'TIP'

排错
- 「app not available / 无法购买」：Apple Music 在部分情况下被当作系统内置 App。
  先在 iPhone 上删掉「音乐」，到 App Store 手动「获取」一次，再回来跑脚本。
- 「license required」：确认已加 --purchase（本脚本已带）。
- 想要别的设备变体：把 --platform iphone 换成 ipad。
- 想看历史版本：ipatool list-versions -b com.apple.Music
  然后 ./get-ipa.sh <external-version-id>
TIP
