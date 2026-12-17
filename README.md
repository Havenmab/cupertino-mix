# cupertino-mix

Apple Music（iOS 27.2.1 / build 24B156）**AutoMix / Smart Transitions** 静态逆向研究。

目标：在自研客户端上 1:1 复现 iOS AutoMix 的选曲、切点、打分与 DSP 行为。

- 证据来源：iOS 27.2.1 根文件系统 + dyld 共享缓存（5.9 GB）静态反汇编，无真机
- 交叉验证：[And-Mix](https://github.com/yuanxiaona09/And-Mix)（macOS 26B131 逆向 / Android Xposed 模块）
- 所有结论按地址级证据给出，并标注置信度（已证实 / 高置信 / 推断）

## 结论速览

1. 算法在系统框架里（`_SonicKit_MusicKit` / `MediaPlaybackCore`），不在 `Music.app`
2. 过渡是数据驱动的：`data/TransitionStyles.json`（24 条样式）+ `data/DSPGraph.dspg`（信号链）
3. 选择确定性：`seed = DJB2(round(outMs) + "" + round(inMs))` → 分数×1000 的毫点轮盘
4. 打分：`score = base(style) × ∏factors + 0.001×overlap`（仅当 >0）；base 按策略族（BM 8/12=20、9=50；Hiphop 15/18=100；Pop 16/20=50；Dance 17=75、19=17）
5. tempo 闸门：自然对数域 `|ln(out) − ln(in·2^k)| ≤ 0.16 / 0.287`，k∈{0,1,2}（八度折叠）
6. 调性：五度圈两张 12 项表；`similar`=关系大小调、`compatible`=同调式相邻；门在 style 9（乘性因子）与 style 17（提前返回 0）
7. loudness：`ratio = mean(region)/mean(trailing)`（双均值须 <0）；阈值 −30 dB / 1.0 dB/s；窗口变体 (0,1,1)/(−0.25,1,1)/(−0.5,1,1)
8. stability：min compatible matching bars = 8、reduced floor = 8、skipped-beat = 2；requireBeatStability 按策略（Dance/Filtered/SoftSkip=true，HipHop/Pop=false）
9. vocal：`significant = strength ≥ 3 && strength ≠ 5`；style 9 的 factors[3] = 逐拍人声 crossing（true → 因子 0）
10. DSP：`Gain → AURemixFX → Filter → HP/LP →（dry | delay→reverb→HP2→LP2）→ Mixer`；48 个 parameterId 已映射到图参数
11. genre gate 的数据现实（2026-12-17 设备日志）：genre id 集合含根流派 `34`（"Music"）；J-Pop/Anime 等曲目 `relationships.genres` 可能只回根 `34`；Soundtrack（16）不在任何 family 的 allowed；无 family 匹配时客户端做一次通用 filtered 家族的无门重试（工程偏离，见 `docs/dig-genre.md`）
12. A1 fallback / dead-air / gapless 层来自 And-Mix 25G83/26B131 参考（并非 iOS 27.2.1 原文；iOS §24.2 已证 −50 dB 阈值不在 24B156）——按 macOS-derived adapter 层处理（`docs/planner-27.2.1-rules.md` §6）

## 目录

| 路径 | 内容 |
|---|---|
| `docs/automix-spec.md` | 总规格 §1–§25：全部定论、证据与置信度 |
| `docs/automix-impl.md` | 实现规格：流水线、字段级 schema、状态机 |
| `docs/automix-recipe.md` | 24 条过渡样式完整自动化表 + DSP 图 + 参数表 |
| `docs/dig-*.md` | 六个专项挖掘报告（tempo / tonality / loudness / stability / scoring / dsp）+ 早期合并报告 |
| `docs/planner-27.2.1-rules.md` | 决策链 27.2.1 运行细则：native 候选网格/trim/shift、门与打分、样式标量、RateSchedule、A1 fallback（2026-12-17 同步） |
| `docs/dig-genre.md` | genre gate 数据现实与兼容处理（根流派 34 / J-Pop·Anime 只有根 / Soundtrack 16 / 无门重试） |
| `docs/macos-26B131-crosscheck.md` | macOS 27.2.1（26B131）引擎对照：调度层/时钟、AutomationEffectParameter 69 项、DSPGraph 默认、FreezeReverb→CPlatinumVerb、AVAudioMix 图驱动 |
| `kotlin/` | 决策链 Kotlin 实现 + 参考 DSP/分析/集成（61 个 .kt、183 个测试；纯 JVM，无 Android 依赖） |
| `data/` | `TransitionStyles.json`、`DSPGraph.dspg`、`cache-index.tsv`（dyld 镜像索引） |
| `tools/macos27/` | macOS 26B131 RE 工具与导出（dyld 映射规则、exports trie/函数起点/调用图、`aep_table.txt`、专项笔记） |
| `tools/analysis/` | 分析脚本：缓存索引、镜像 carve、元数据 dump、配方生成、地址解析 |
| `tools/dig-scripts/` | 各专项挖掘脚本（含 `cache2.py` / `witness.py` / `ldrref.py` 等） |
| `evidence/` | 文本证据：类型名、字段名、oslog 字符串 dump、关键字扫描、符号表 |
| `notes/` | 早期 Music.app 包结构笔记、界面设计拆解 |

## 复现

需要一份可读的 iOS 根文件系统（本研究的路径为 `/home/ubuntu/ios27.2`，脚本内可改）：

```bash
python3 tools/analysis/dyld_index.py       # 扫描 dyld 缓存，建镜像索引（cache-index.tsv）
python3 tools/analysis/carve_text.py <img>  # 抠出 __TEXT → 可被 llvm-objdump 反汇编的镜像
llvm-objdump -d --no-show-raw-insn <img> > out.asm
python3 tools/analysis/dump_meta.py        # 导出 .types.txt / .reflstr.txt / .oslog.txt
python3 tools/analysis/build_recipe.py     # 生成 24 条样式规格表
```

反汇编里的地址均为镜像 vmaddr；数据段需按 subcache 的 vaddr mapping 读（见 `tools/dig-scripts/cache2.py`）。

## 未包含（有意排除）

- iOS 系统二进制、carve 出的 Mach-O 镜像、dyld 缓存 —— Apple 版权物，可用 `tools/` 从自有 rootfs 重建
- App Store 截图
- And-Mix 源码 —— 该仓库无 LICENSE，仅在此给出链接作为交叉验证来源
- 原始 rootfs / IPA（数 GB 级）

## 声明

- 本研究仅用于互操作与学习。`data/TransitionStyles.json` 与 `data/DSPGraph.dspg` 是 Apple 随系统分发的数据，版权归 Apple，如再分发请自行评估风险。
- `kotlin/` 为独立重写的实现骨架（未复制 And-Mix 代码），依据本仓库的静态分析结论。
- `kotlin/` 于 2026-12-17 与客户端 `am-client` 的 `automix` 模块同步：决策链（120 测试）+ 参考 DSP/分析（54 测试）+ 参考集成 `ReferenceAdapter`（9 测试），共 **183 个测试**（1 个需真实音频 fixture 的 mel 对拍用例在 fixture 缺失时 skip）。依赖：Kotlin 2.0.21 / JDK 17（`jvmToolchain(17)`；只有 JDK 21 的机器可临时改 `jvmToolchain(21)` 本地验证）/ kotlinx-serialization-json 1.7.3 / JUnit 5。
- `build.gradle.kts` 原先自带 `repositories { mavenCentral() }`，与 `settings.gradle.kts` 的 `RepositoriesMode.FAIL_ON_PROJECT_REPOS` 冲突导致无法配置工程；已删掉该块（仓库只在 settings 声明）。
- 参考 DSP/分析实现（`kotlin/.../dsp/`、`analysis/`）来自客户端：AUReverb2 / SmartReverbReturn / style 8 滤波 / AUNewTimePitch / 自动化曲线 / mel frontend / loudness 曲线 / structure peaks / InstrumentActivity。注意 remix 混响用 AUReverb2 只是近似（真身 CPlatinumVerb，见 `docs/macos-26B131-crosscheck.md` §5）。

## 致谢

- [And-Mix](https://github.com/yuanxiaona09/And-Mix) —— macOS 侧逆向实现，为本研究提供了大量交叉验证点
