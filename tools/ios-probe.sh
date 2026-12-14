#!/usr/bin/env bash
# 在 /home/ubuntu/ios27.2 变得可读之后运行：只做就地取证，不复制大文件
set -uo pipefail
ROOT="${1:-/home/ubuntu/ios27.2}"
OUT="${2:-./ios-probe}"

if ! ls "$ROOT" >/dev/null 2>&1; then
  echo "[x] 读不了 $ROOT —— 权限还没放开。见对话里的 chmod 建议。" >&2
  exit 2
fi

mkdir -p "$OUT"
say() { printf '\n\033[1m== %s\033[0m\n' "$*"; }

say "0. 根目录概览"
ls -la "$ROOT" | head -25
echo "--- 版本线索 ---"
for f in System/Library/CoreServices/SystemVersion.plist System/Library/CoreServices/SystemVersion.json; do
  [ -f "$ROOT/$f" ] && { echo "$f:"; python3 -c "import plistlib,sys;print(plistlib.load(open(sys.argv[1],'rb')))" "$ROOT/$f" 2>/dev/null || head -c 600 "$ROOT/$f"; }
done

say "1. dyld 共享缓存"
CACHE_DIR="$ROOT/System/Library/Caches/com.apple.dyld"
ls -lsh "$CACHE_DIR" 2>/dev/null | head -20

say "2. 关键框架是否单独存在"
for fw in MediaPlaybackCore MusicUI MusicKit MediaCoreUI MusicKitInternal AVFAudio AudioToolboxCore; do
  for base in System/Library/PrivateFrameworks System/Library/Frameworks; do
    p="$ROOT/$base/$fw.framework"
    [ -d "$p" ] && echo "  $base/$fw.framework  $(du -sh "$p" 2>/dev/null | cut -f1)  二进制:$(ls -l "$p/$fw" 2>/dev/null | awk '{print $5}')"
  done
done

say "3. 在共享缓存里搜关键字（就地，不复制）"
BIG="$CACHE_DIR/dyld_shared_cache_arm64e"
if [ -f "$BIG" ]; then
  echo "  $(ls -lsh "$BIG" | awk '{print $1, $6, $7, $8}')"
  echo "  单次扫描（关键字计数）:"
  # 一次遍历，避免对几 GB 文件反复扫
  grep -a -o -E 'elastique|zplane|AutoMix|SongTransition|crossfade|beatmatch|downbeat|tempoEstimat|harmonicMix|MPCAudioSpectrumObserver' "$BIG" 2>/dev/null \
    | sort | uniq -c | sort -rn | sed 's/^/    /'
else
  echo "  没找到 $BIG"
fi

say "4. 时间拉伸 / 音频分析类私有框架"
ls "$ROOT/System/Library/PrivateFrameworks" 2>/dev/null | grep -iE 'audio|sound|media|music|beat|dsp|signal' | head -20

say "5. 已装的 Music.app（如果有）"
ls -d "$ROOT"/Applications/*.app 2>/dev/null | head -20

say "完成。把 $OUT 之外不需要的都不复制，先看这份报告。"
