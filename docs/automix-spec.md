# AutoMix / Smart Transitions —— 复现规格（v2）

目标：在自己的客户端上 1:1 复现 iOS 27.2 的 AutoMix。证据来源标注：`JSON`（TransitionStyles.json）、`DSP`（DSPGraph.dspg）、`META`（Swift 类型/字段元数据）、`LOG`（oslog 字符串原文）。

## 1. 数据来源：TransitionInfo

- 每首歌的节拍/段落数据由 **MediaAPI 下发**：`[TransitionInfo] Executed MediaAPI network request for transition info - adamID: %s, contentID: %s` `LOG`
- 本地缓存 `TransitionInfoStorage`；离线场景走 `MusicKitTransitionInfoOffline` `META`
- 结构类型：`MusicKitTransitionInfoElement`、`FullSmartTransitionData`、`MFSmartTransitionParameters` `META`
- 字段推断（`META` reflstr）：`beats`、`downbeats`、`phrases`、`sections`、`beatStabilityMap`、`averageTempo`、`beatsPerBar`、`beatDuration`、`expectedStereoDuration`、`expectedSpatialDuration`、`endOffsetInMilliseconds`

## 2. 决策管线（TransitionPlanner）

```
TransitionInfo(outgoing) + TransitionInfo(incoming)
   ↓ Criteria + Configuration
CandidateGenerationStrategy[] → candidates[]（每个带 score）
   ↓ CandidateSelector（selectionMode）
   ↓ StylingStrategy（styleCatalog）→ styleID + automations
   ↓ TransitionScheduler
TransitionPlacement{outgoing,incoming} + TransitionTimeMap + transition duration
```

### Criteria 字段（`META`）

- `maximumTransitionComplexity` —— 超过则算法被排除
- `maximumBarCount` —— 过渡最多几小节
- `maximumPreferredOffsetFromSongBoundary`
- `alignmentDurationLimitInMilliseconds`
- `defaultMaximumTransitionDuration` / `defaultMaximumIncomingEndSongTime`

### Configuration 字段（`META`）

- `continuousTransitionScheduler`、`DefaultContinuousTransitionScheduler`、`DefaultSteppedTransitionScheduler`
- `playbackAlignmentSchedule`、`playbackTransitionTimeRange`
- `beatStabilityMap`、`beatEvents`、`downbeatEvents`、`phrases`
- `outgoingSongTransitionData` / `incomingSongTransitionData`
- `stretchedSongTime` / `stretchedSongTimeInvalid` / `timeStretchingState` / `playbackRateRamp`

### 候选生成策略（`META`，可见 6 个）

- `BeatMatchedDanceCandidateGenerationStrategy`
- `BeatMatchedHipHopCandidateGenerationStrategy`
- `BeatMatchedPopCandidateGenerationStrategy`
- `BeatMatchedFilteredCrossFadeCandidateGenerationStrategy`
- `DeadAirRemovalCandidateGenerationStrategy`
- `FallbackCrossFadeCandidateGenerationStrategy`

配套：`CandidateSelector`、`selectionMode`、`score`、`candidates`、`strategies`、`generationStrategies`

### 选择与风格化

- `StylingStrategyCatalog` / `DefaultStylingStrategyCatalog` / `TransitionStyleCatalog`
- 每个流派一套 `StylingStrategy`，按 `styleID` 从 `TransitionStyles.json` 取指令
- 日志：`All algorithms: Styling result selected.` / `... no styling result selected.` `LOG`

## 3. 复杂度枚举与降级规则

取值（`META` reflstr）：`crossFade`、`crossFadeWithEffects`、`beatMatchedCrossfade`、`beatMatchedFilteredCrossFade`、`smartCrossfade`、`fallback`、`fallbackCrossFade`、`metadataMismatchCrossfade`、`timeStretchedCrossFadeWithEffects`

降级规则（`LOG` 原文）：

- 任一端 timing accuracy 有问题 → 不允许过渡
- 两端都不是订阅内容 → `.fallback`
- 空间音频资产缺 edit list → `.crossFadeWithEffects`
- 算法复杂度 > `maximumTransitionComplexity` → 该算法被排除
- 时长不确定 → `Confidence in duration` 分级（High: delta < 阈值；None: delta ≥ 阈值）

## 4. 24 种过渡样式

完整自动化表见 `automix-recipe.md` 第 3 节。索引：

Gapless / constant-power cross-fade / constant-power long fade-out short fade-in / splice / overlap / overlap + Reverb / Ease-in Ring-out / Ease-in Ring-out + Reverb / BM - Short filter high to low / Beat-matched long fade-out short fade-in - Same Bar num / Beat-matched long fade-out dynamic fade-in / BM - Filter high to low / BM - Filter expansion / BM - Filter long out short in + delay / BM - Filter long out short in + Reverb / BM - Long filter high to low / BM - Filter soft + Reverb / No vocal clash one / Hiphop - Delay out / Pop - Delay out / Dance - Repeater / Hiphop - Looping / Dance - Any Key / Pop - Reverb

## 5. DSP 图（`DSP`）

```
Input → Gain1 → AURemixFX → AUFilter → AUHipass1 → AULowpass1
        ├→ Gain2 → AUDelay → AUReverb → AUHipass2 → AULowpass2 → Gain4
        └→ Gain3
        Mixer(Gain3, Gain4) → Output
```

48 个可自动化参数，核心：`out_gain`、`ts_rate`（时间拉伸倍率）、`lp_cutoff_freq`、`hp_cutoff_freq`、`send_mixer_gain`、`fx_mixer_wet`、`fx_reverb_dry_wet`、`fx_reverb_{high,low}_frequency_decay_time`、`fx_reverb_min_delay_time`。插值 7 种：`linear`、`ease-in-0.5`、`ease-out-0.5`、`ease-out-2`、`ease-in-4` 等。

## 6. 运行时状态机与时间参数（`LOG`）

```
ITEM TRANSITION SETUP → START → PIVOT → END     （异常分支 CANCELLED）
```

- `transitionsEnabled` / `transitionStyle` / `userTransitionPreference` / `crossfadeDuration` / `transitionSource`
- `transition duration: %3.2f`、`transition strategy: %@`
- `cold-start margin`：`Effective start %f within cold-start margin %f of overlap start %f, cancelling transition`
- `adjustabilityMargin`：`Failed to apply Smart Transition - too late in outgoing song ... adjustabilityMargin: %f`
- `additionalSetupBuffer`：计算失败时的附加缓冲
- 最短时长：`transition duration (%f) is too short`
- 回退重算：`Backward seek detected: currentTime %f < stored constraint %f`

## 7. 仍缺的数值

| 项 | 原因 | 补法 |
|---|---|---|
| `defaultMaximumTransitionDuration` 秒数 | 无本地符号表 | 设备 `log stream` 抓 `transition duration:`，或反汇编 getter |
| `maximumBarCount` 默认值 | 同上 | 同上 |
| `adjustabilityMargin` / `additionalSetupBuffer` | 同上 | 日志会打印实际值 |
| 候选打分权重 | 无源码 | `selectionMode` 日志 + 多曲目 AB |
| TransitionInfo JSON schema | 服务端 | 抓 MediaAPI 响应 |

```bash
log stream --device --level debug \
  --predicate 'eventMessage CONTAINS "[ALC" OR eventMessage CONTAINS "transition duration"' \
  --style compact
```

## 8. Android 侧映射

| iOS | 自己 repo |
|---|---|
| TransitionInfo（MediaAPI） | 自建曲目分析：BPM/beat/downbeat/phrase/section，落库 |
| MusicUnderstanding 四模型 | beat-this / madmom、CNN 调性、结构分段、BSRNN 分轨 |
| TransitionPlanner | 纯 Kotlin 决策层：候选生成 + 打分 + 选样式，字段名照抄 |
| TransitionStyles.json | 直接照抄 24 条样式作为可配置资源 |
| DSPGraph + AU 链 | AAudio/oboe 双流混音 + 参数自动化；`ts_rate` 用 Rubber Band；biquad 滤波；Freeverb 混响 |
| AURemixFX | 分轨模型输出做 stem 增益/静音 |
| ITEM TRANSITION 状态机 | 播放器状态机 + cold-start margin / adjustabilityMargin |

## 9. 常量证据（静态推断，附置信度）

`_SonicKit_MusicKit` 的 `__const` 里落在 0.05–64、且为 0.25 整数倍的 double 全集：

```
0.5 x6   1.0 x22   2.0 x12   3.0 x1   7.0 x1   8.0 x2   10.0 x5
12.0 x1  15.0 x1   18.0 x1   20.0 x3  23.0 x1  32.0 x2   40.0 x3
```

结合 `MusicSettings` 二进制里仅有的两个同量级 double（1.0、12.0）：

| 项 | 推断值 | 置信度 | 依据 |
|---|---|---|---|
| Crossfade Duration 范围 | 1 – 12 s | 高 | MusicSettings 里只有 1.0 与 12.0 落在这个量级 |
| `defaultMaximumTransitionDuration` | 10.0 或 12.0 | 中 | 10.0 出现 5 次、12.0 出现 1 次 |
| `maximumBarCount` | 4 或 8 | 低 | Int 常量不进 double 池 |
| `adjustabilityMargin` | 0.5 / 1.0 / 2.0 之一 | 低 | 三者均高频 |
| `additionalSetupBuffer` | 0.5 / 1.0 之一 | 低 | 同上 |

**为什么不能再往下钉**：包内 `localSymbolsSize = 0`，Swift 内部函数全部无符号；常量以 `adrp+ldr` 引用字面量池，没有名字可锚定。要精确到数值只有两条路：完整反编译逐个函数核对引用，或在真机上抓日志。

## 10. 无设备条件下的校准方案

1. **公开录像测量**：找已发布的 AutoMix 过渡演示片段，对音频做频谱分析，量出两条曲目的重叠时长分布，反推上限与典型值。
2. **反编译交叉验证**：用 Ghidra 加载 `cache-text/_SonicKit_MusicKit`（段偏移已修复），定位引用 10.0 / 12.0 的函数，看比较逻辑。
3. **行为对齐优先**：先按 spec 把管线跑通，数值取上表中位值，再用公开片段做 A/B 调参。

## 11. 外部交叉验证（And-Mix，取自 macOS 26B131）

仓库：https://github.com/yuanxiaona09/And-Mix —— Android 侧 Xposed 模块，声明逆向自 macOS 27.2.1（26B131），并保留 25G83（macOS 26）的旧实现。

### 一致性证据（最强的一条）

`stage2/android/resources/transition_styles_27.json` 与本机 iOS 27.2.1 的 `TransitionStyles.json`：

```
sha256 4f3ec26017d936294b88cd03144fe903ecd34bdca5847c28d8375affeaa46d83  （两边完全一致）
```

说明 macOS 27 与 iOS 27.2.1 共用同一份样式数据。

### 它补上了我们缺的两块

**① 插值曲线的确切数学**（`TahoeStyleCatalog27.java`，附 25G83/26B131 地址）：

| 曲线 | 公式 |
|---|---|
| linear | t |
| ease-in-0.5 | 1 - sqrt(1 - t) |
| ease-in-2 | t² |
| ease-in-4 | t⁴ |
| ease-out-0.5 | sqrt(t) |
| ease-out-2 | 1 - (1-t)² |
| ease-out-4 | 1 - (1-t)⁴ |

**② placement 的解析式**：relative == 1 时取 `end + offset`，否则取 `start + (end - start) × relative + offset`。
参数值可以是标量，也可以是 `bpm` / `beat_length`(=60/bpm) / `dynamic_beat_length`（BPM 有效窗口 20–300，越界取 120）。

### 我们漏掉的字段：`duration` = 每种样式的小节数

之前只导出了 id/name/offset/instructions，漏了 `duration`（And-Mix 里叫 `durationBars`）：

| 样式 | 小节数 |
|---|---|
| 5 BM - Short filter high to low | 2 |
| 8 / 9 BM - Filter high to low / expansion | 8 |
| 12 BM - Long filter high to low | 16 |
| 13 BM - Filter soft + Reverb | 10 |
| 14 No vocal clash one | 10 |
| 15 / 16 / 18 / 20 Hiphop·Pop 系列 | 4 |
| 17 Dance - Repeater | 16 |
| 19 Dance - Any Key | 8 |
| 其余（非 beat-matched） | null |

这直接给出 `maximumBarCount` 的实际使用上限（16 小节），比早先按 10.0 / 12.0 秒推测可靠得多。

### And-Mix 补充的规则（我们这边没有）

- 策略与流派映射：Dance→genre 17、styles [17,19]；Filtered→52 允许 / 89 禁止流派、styles [8,9,12]；HipHop→genre [15,18]、styles [15,18]；Pop→genre [14]、styles [16,20]
- 网格选择：Dance/Filtered 用 firstPhraseStartDownbeat，HipHop/Pop 用 lastSection
- 多策略择一用 DJB2 哈希（DJB2(outExpectedMs + inExpectedMs)）做确定性种子 + 分数加权选择 —— 与我们从 Swift 元数据看到的 HashCalculator / RandomIndexGenerator 对得上
- 节奏兼容闸门：紧阈值 0.16、扩展阈值 0.287（Style 12 用扩展值，且用缩放后的 BPM）
- 时长规则：>=60s 时取 max(0, D-30)×0.5；<60s 时取 min(D, 2.0)
- 打分样例：Style 17 = 75.0 × trailingLoudnessRatio + 0.001 × endpointDiff；Style 19 = 17.0 × (leadingVocals ? 0.75 : 1.0) + 0.001 × endpointDiff
- send_gain 在前 2 秒从 0 升到 0.75（与 JSON 一致）

### 两个来源的一处矛盾

And-Mix 的 `incomingMinBars` 是 Dance 16 / Filtered 16 / HipHop 9 / Pop 9；而 JSON 的 `duration` 是 Dance 16,8 / Filtered 8,8,16 / HipHop 4,4 / Pop 4,4。
两者不是同一概念的两种写法，至少有一个错，或来自不同 build。建议以 iOS 27.2.1 的 JSON 为准，把这个值当待验证线索。

### 使用它的边界

- And-Mix 的数值逻辑相当一部分在 native 库里（`TahoeDuration.java` 有 30 个 static native），仓库不含 .so 源码，所以它也没公开那些常量。
- 它逆向的是 macOS 26B131，我们手上是 iOS 27.2.1 (24B156)。数据层已证明一致，但 planner 代码可能不同版本；作者自己也注明 macOS 26 的 planner 是 frozen 的另一套。

（以下为第二轮新增）

## 12. 第二轮静态深挖（调性 / 稳定性 / DSP）

### 12.1 KeyModel 的 35 类标签（metadata 实读）

```
No Key | C,C#,Db,D,D#,Eb,E,F,F#,Gb,G,G#,Ab,A,A#,Bb,B (major 1..17)
       | Cm,C#m,Dbm,Dm,D#m,Ebm,Em,Fm,F#m,Gbm,Gm,G#m,Abm,Am,A#m,Bbm,Bm (minor 18..34)
sampleRate 22050, audioDurationSeconds 30, outputTimeFrameCount 1293
```

等音异名（C#/Db）分属不同类；模型输出是逐帧概率而非整曲一个调。

### 12.2 调性：Tonality(tonic, mode) 与兼容规则

- 类型：`Tonality`{`tonic`,`mode`}、`TonalityMode`、`TonalityTonic`、`TonalityMap`
- 规则（四条 oslog 分支合并）：**identical OR TonalityMap 判 compatible OR melodicness 不显著**；任一缺失 → 不兼容
- reflstr 里还有两组枚举 case：`identical, similar, compatible, incompatible` 与 `identical, compatible, incompatible`（疑似 TonalityCompatibility 层）

### 12.3 BeatStabilityMap

- `BeatStabilityMap { regions }`（1 字段），`BeatStabilityMapRegion { startEvent, endEvent, stableTimeSignature, stableBarDuration, firstBar, barsExcludingFirst }`（字段名来自 reflstr 顺序）
- 事件类型含 `songTime/beatIndex/downbeatIndex/segmentIndex/sectionIndex`；case：`beat/downbeat/segmentBoundary/sectionBoundary`
- 用法：稳定性是**策略级开关**；要求时候选必须落在 stable bar range（scaled 与 shifted 两套都查），缺失即弃；另有 `minimum compatible matching bar count` 与 `maximum insignificant outgoing skipped beat count` 两个阈值

### 12.4 DSP 参数映射

见 `dig-dsp.md`：48 个 parameterId ↔ 40 个 RX* + 4 个 Ga* + LP/HP/DL/RV，均有默认值；`ts_rate` 不在图内（走 TimeStretch）。

## 13. loudness / vocal 模型（第二轮，已闭环，详见 dig-loudness.md）

- **ratio 公式**：`trailingLoudnessRatio = mean(region) / mean(trailing)`（region ÷ trailing），两均值都必须 < 0，否则 nil
- **均值**：闭区间内全部 `LoudnessSample{value, songTime}` 的 dB 值算术平均（非功率平均）；空区间 → nil
- **阈值**：平均响度显著 > **-30 dB**；`|fade rate| >= 1.0` 判显著（`Fade rate is significant`）
- **窗口**：`region=[a,a+b]`、`trailing=[a+b,a+b+c]`，经 `t = start + f*(end-start)` 映射到 songTime；7 个打分调用点中 5 个用 (0,1,1)
- **采样**：间隔来自分析数据 `samplingFrequency`（`LoudnessCurve{value, samplingFrequency}`）；iOS 无固定 0.5s/每拍常量
- **vocalMap**：不是采样序列，而是 `VocalActivityMap{regions:[songTimeRange, vocalActivity{kind,strength}]}`；`significant = strength >= 3 && strength != 5`；`leadingVocals = ∃ significant 且 start <= 最后 leading beat`
- 附带：outgoing 侧最短 2.0 s、起点回看 10.0 s、ceiling 未命中退回最后样本
- 实现：Kotlin 侧 `model/LoudnessModel.kt` + 测试（6 条）已落地

## 14. 调性关系与 tonalityTag（第二轮，已闭环，详见 dig-tonality.md）

- **`TonalityMap` 不是兼容表**，而是分段调性图 `{ start: Tonality?, main: Tonality, end: Tonality? }`（与 `MelodicnessMap`/`LoudnessMap` 同构）
- **`Tonality`** = `(tonic, mode)`；`TonalityTonic` 12 值（0 aFlat … 11 g，黑键只用降号）；`TonalityMode` = major(0) / minor(1) / neutral(2)
- **关系判定**（`0x2c0b50d1c`）：identical 快路径 → 跨调式走关系大小调 → 同调式走五度圈相邻（`max==min+1` 或 0/11 环绕）→ 查表
- 两张 12 项表在 `__AUTH_CONST` `0x2dd7be920`(minor) / `0x2dd7be958`(major)，字节已导出并与 And-Mix 逐元素一致：

```
minor: 1,8,3,10,5,0,7,2,9,4,11,6      (A E B F# C# G# D# A# F C G D)
major: 4,11,6,1,8,3,10,5,0,7,2,9      (C G D A E B F# C# G# D# A# F)
```

- **语义**：`similar` = 关系大小调（同圈位，C大↔A小）；`compatible` = 同调式且圈位相邻（属/下属调）；**同主音大小调 = incompatible**；`neutral` 除 identical 外永不兼容
- **打分**：style 17 处的调性因子就是 **0.0/1.0**（identical 或 melodicness 不显著 → 1），与 tempo tag `cmp #0xfb` 并列；第二个函数用「非 incompatible 或 melodicness 不显著」
- **tonalityTag**：字段 `tonic | (mode<<8)`，`0x0300` = absent；`>0` 兼容 / `0` 缺失 / `<0` 不兼容
- 实现：Kotlin 侧 `model/Tonality.kt` + 6 条测试

### 方法学修正

carve 出来的 `cache-text/*` 只有 `__TEXT` 的 fileoff 有效；`__DATA_CONST/__AUTH_CONST/__DATA` 的 fileoff 指向同一 subcache 里的别的镜像。读数据段必须按 subcache 文件头的 vaddr mapping 换算（`.73`→`0x2c0400000`，`.79.dylddata`→`0x2dcc00000`），工具见 `dig/cache2.py`。这解释了此前若干常量「找不到」的原因。



## 15. 第三轮：T1 / T2 / T3 + tempo 调用者（详见 dig-tonality.md §10）

- **T1**：并不存在「4 值调性枚举」。reflstr 里相邻的 4 个 case 名其实是两个 2-case 枚举：`TempoCompatibility{identical, similar}` 与 `TempoRelationship{compatible, incompatible}`。`0x2c0b50d1c` 返回的 0..3 只是位序判别值，无具名类型。
- **T2**：`TonalityMap` 的 `main` 是唯一被消费字段（打分链 F1/F2 只收单个 `Tonality`）。唯一物化点 `0x2c0b56470`：absent → `0x3000000`，否则 `tonic<<16 | mode<<24`。`start`/`end` 未参与打分/兼容判定。
- **T3**：style 9 在汇编层**没有**调性门；全镜像只有 style 17 分支有（`cmp x25,#0x11`）。And-Mix 把 9 也列入 gate 与 iOS 证据冲突 → Kotlin `Scorer` 新增 `tonalityGatedStyles`，默认 `{17}`，可配回 `{9,17}`。
- **tempo 调用者**：`0x2c0b707ec` 属 **style 12** 分支（`cmp x8,#0xc` 落空路径）。

### tempo ccmp 方向（对 dig-tempo 的待核）

```
2c0b70838: cmp  w8, #0xfb          ; w8 = expanded(0.287) tag
2c0b7083c: mov  w8, #0xfc
2c0b70840: ccmp w26, w8, #0x0, ls  ; 若 expanded compat 则比较 tight(0.16) 与 0xfc，否则 flags=0
2c0b7084c: fcsel d8, d10(0), d9(1), lo
```

按指令语义：`d8 = 1.0` 当且仅当 **expanded 兼容且 tight 不兼容**（tight tag == 0xFC）。这不是「兼容布尔」，而是「仅靠扩展阈值才兼容 / 需要拉伸」这类标志位；不推翻 dig-tempo 的「tight ≤0xfb 才兼容」。

## 16. 第三轮：loudness 残留（L1–L4，详见 dig-loudness.md §12）

- **L1 基准窗口**：就是 **incoming（scaled）候选区间**。macOS 25G83 的 C 实现 `tempo_relationship.c` 里 `am_apple_trailing_loudness_ratio(samples,count,has_vocal_map,incoming,trailing_duration,&ratio)` 逐条对应 iOS 的 `[a,a+b]/[a+b,a+b+c]` 与 `b=c=1`；调用方传 `trailing_duration = incoming.end - incoming.start`。**Swift 属性名不可得**：符号表 3331 项里 3094 个定义符号被 redacted，访问器是协议 witness thunk，链上还夹 runtime once/锁（卡点明确，对实现影响为 0）。
- **L2 samplingFrequency**：`fs = sampleCount / durationSeconds`，`rint(fs)==2.0` 时强制 2.0；`time_i = i/fs`。iOS 里没有写死采样率常量——它是 payload 字段（`LoudnessCurve{value, samplingFrequency}`）。
- **L3**：`Target loudness ceiling = -30.0 dB`（扫描 `[max(end-10s,0), end]` 取第一个 > -30 的样本，找不到用最后样本）；回看 10.0 s；最短 2.0 s；duration-delta 槽位不可读，取 And-Mix 默认 **2.0 s**（高置信推断）。
- **L4**：两个非常量调用点是窗口变体 `(a,b,c) = (-0.25,1,1)` 与 `(-0.5,1,1)`（region 起点前移 25%/50%），仍为 region + 等长尾窗；全局 `0x2c0b75918` 的常量是 **-0.25**（初始化器 `0x2c0b75560` 的 `mov x9,#-0x4030000000000000`）。
- Kotlin：`LoudnessModel` 增 `samplingFrequency()`、`outgoingStartSample()`、ceiling/lookback/min-window 常量、`WINDOW_LEAD_25/50` 及测试。

## 17. 第三轮补充：TonalityMap.start/end 与打分权重新发现

### 17.1 `TonalityMap.start/end` = 写而不读的载荷字段

- 唯一生产链是 `0x2c0b51da8`–`0x2c0b52428` 的 Swift 合成解码器（按 field-offset 向量填结构体），不是打分代码
- 物化函数 `0x2c0b56470` 全镜像只有一个调用者，且槽位写死为 `Attribute.main`（`Attribute{start=0, main=1, end=2}`，`mov w1,#1`）
- 全镜像 Optional<Tonality> 缺失判定仅 5 处（F1×2、F2×2、物化函数 `cmp #0x300`），不存在逐个比较 start/main/end 的代码
- CodingKeys：线上键 `beginning / ending / main / percentDeviation`，字段名 `start / main / end` → 显式 CodingKeys，属 Codable 载荷
- **实现建议**：`TonalityMap` 建模为可序列化 DTO，只消费 `main`，start/end 原样透传（编码键用 beginning/ending）；不要参与兼容判定

### 17.2 新发现：打分 base 权重在 And-Mix Java 与 C 之间冲突

| 来源 | style 8 | style 9 | style 12 | 默认 |
|---|---|---|---|---|
| And-Mix Java（26B131） | 20.0 | 50.0 | 20.0 | 100.0 |
| And-Mix C（25G83/25A354） | 10.0 | 15.0 | 10.0 | — |

iOS 27.2.1 常量池实测：`15.0` 存在（`0x2c0bf39b8`）、`10.0`/`20.0`/`100.0`(`0x2c0bf3a48`)/`75.0` 均存在，但 **`50.0` 完全不存在**；`fmov #17.0` 只有 1 处、`#0.75` 8 处。

→ 50.0 缺失对 Java 版「style 9 base = 50」不利，C 版的 15.0 反而对得上；但 C 版还有额外因子（bar_factor / matched_bars / crossing / eligibility），27.2.1 是否保留需验证。**已开 task-14 追这条**，结论出来前 Kotlin Scorer 的 base 表保持 Java 版并标注待验证。

## 18. 第四轮：stability S2/S3 + vocal kind（详见 dig-stability.md §5–§7）

### 18.1 requireBeatStability 是编译期常量

`0x2c0b5fcfc` 的 prologue `str w1,[x19,#0xc]` 表明 `[x19+0xc]&1` 只是第 2 个参数；全部 5 个调用点都传常量 **1,1,0,0,1**（bar/region 族候选生成；第 5 个是 shifted 变体，对应 tag 0x10/0x14）。⇒ 3 个特化 true、2 个 false，按 per-style 常量处理。

未闭环：把 4 个同构特化对到 BeatMatchedDance/HipHop/Pop/FilteredCrossFade 需要协议 witness 表；全量检索无命中（镜像无 8 字节绝对指针 / 4 字节相对指针，`.79.dylddata` 也无），符号表 redacted。影响了名称映射，不影响取值域。

### 18.2 阈值

- **minimum compatible matching bar count = 8**（立即数 8 @ `0x2c0b6b454`、`0x2c0b71168`）；与 macOS 参考 `matched_bars > 7`（≡≥8）、Style 8 的 `bar_count/8.0` 一致
- **「reduced to minimum bar count」的 floor = 8**（`0x2c0b81864` `cmp w24,#1; mov w8,#8; csel`）
- **maximum insignificant outgoing skipped beat count = 2**（`0x2c0b81b6c mov w8,#2`；参数顺序未完全对齐 → 中等置信）

### 18.3 vocalActivity.kind

- `VocalActivityKind` = singing / speech / rapping（声明顺序 raw 0/1/2）
- **判定里不用 kind**：两个 vocal 相关函数区里没有 `cmp w?,#0/1/2`，只有 strength 的 `cmp #3` / `#5`；And-Mix 的 `TahoeVocalInterval` 也没有 kind 字段
- 复现：kind 仅作数据字段，门控/打分只用 `strength>=3 && strength!=5` 与区间关系

- Kotlin：新增 `model/StabilityModel.kt`（阈值）、`VocalActivityKind` + `VocalActivityRegion.kind` 默认值，及测试

## 19. 第五轮：打分 base 与 factor 结构（dig-scoring.md）

**结论：base 与 And-Mix Java(26B131) 一致；C 的 10/15 是旧版本。factor 结构比 Java 复杂。**

- 合并函数 `0x2c0b65adc`：`score = base × ∏factors`；若 >0 再加 `0.001 × overlap`（与 C 的 `am_apple_candidate_score`、Java `combineScore` 等价）
- 因子个数的常量：`0x2c0bed580 = 6`（style 9）、`0x2c0bebf70 = 4`（style 8/12/17/19）
- **50.0 是立即数**：`mov x8,#0x4049000000000000; fmov d1,x8`（3 处），不在 __const → 之前扫描找不到 50.0 是方法问题
- **15.0 本镜像零引用** → 不是 iOS 27.2.1 的 base（C 版的旧值）

| style | base | 因子数 | 因子 |
|---|---|---|---|
| 8 | 20.0 | 4 | tempo, vocals, bar 比例, loudness |
| 9 | 50.0 | 6 | tempo, 两个未知布尔/比例, vocals, loudness |
| 12 | 20.0 | 4 | 双阈值 tempo, ?, vocals, loudness |
| 17 | 75.0 | 4 | tempo, 调性 0/1, vocals, loudness |
| 19 | 17.0 | 4 | tempo, ?, vocals, ? |
| 15, 18 | 100.0 | — | — |
| 16, 20 | 50.0 | — | — |
| 另一族 | 10.0 / 1.0 | — | 尚未映射到 style id |

- Kotlin `Scorer` 重写为 factor 模型：`baseOf()` 表、`combine(styleId, factors, overlap)`、按 style 组因子；默认调性门 `{17}`；`else` 保持 100.0（10.0 族未映射）
- 与 And-Mix Java 的差：style 16/20 base 应为 50（Java 用 default 100 兜底 → 错）；style 8/12 缺 bar 比例因子；style 17/19 应有 4 因子

## 20. 第六轮：requireBeatStability 的 strategy 映射（dig-stability.md §8）

通过 `__swift5_proto` 一致性描述符 → witness 表（在 `.79.dylddata`，8 字节绝对函数指针）打通了上轮卡点：

| strategy | 目标函数 | requireBeatStability | style id |
|---|---|---|---|
| BeatMatchedDance | 0x2c0b69580 | true | 17, 19 |
| BeatMatchedFilteredCrossFade | 0x2c0b6edb0 | true | 8, 9, 12 |
| SoftSkip | 0x2c0b82d18 | true | 非风格族 |
| BeatMatchedHipHop | 0x2c0b74510 | false | 15, 18 |
| BeatMatchedPop | 0x2c0b78540（Pop 链） | false | 16, 20 |

- Pop = {16,20} 为直接证实（链路里 `cmp x8,#0x10` / `#0x14`）；其余族取 And-Mix 26B131 的 StrategyFamily，与 iOS Pop 比较一致
- SmartCrossFade / DeadAir / Fallback 不走这条检查
- Kotlin `StabilityModel` 增 `STYLES_REQUIRING_STABILITY = {8,9,12,17,19}` 与 `requiresBeatStability(styleId)`

- 另：TonalityMap 三组 CodingKeys 的父类型已解出（§11.7）：分别属于 `AudioAnalysisAttributes.MediaAPI.{Loudness, Key, Analysis}`，字段/Case 均为 beginning/ending/main(+percentDeviation)

## 21. 第七轮：style 9 因子与「10.0/1.0 不是 style base」（dig-scoring.md §7）

- **style 9 因子 2 = `matched_bars > 7`**（`0x2c0b71094: cmp x22,#0x7; b.le …; mov w0,#1`）——与 C 的 `matched_bars > 7 ? 1 : 0` 逐字一致
- **style 9 因子 3（`0x2c0b71200`）**：布尔合格性/交叉检查（成功路径返 1），无小节阈值；按 C 的 6 因子顺序最可能 = **crossing**（1 if not crossing）
- **因子 1（w22，0x2c0b6ff3c `tst w22,#1`）** 对应 C 的 **eligibility**（推断）
- **10.0 / 1.0 不是 per-style base**：它们是其它策略对象的**策略级 base**（被 strategy 描述符/vtable 引用），且这些函数没有 style 分派 → KOTLIN 不再把它们当兜底
- **base 按策略族**：BM(8,9,12)=20/50/20；Hiphop(15,18)=100；Pop(16,20)=50；Dance(17,19)=75/17；其余 style（0–7,10,11,13,14,21+）不走本评分路径（返回 0）
- Kotlin `Scorer`：`else -> 0.0`；新增可选参数 `eligibility / matchedBars / crossing / barRatio` 组因子；测试同步（未知 style 0 分、family base、style 9 布尔因子）

## 22. 第八轮：bar 比例因子与 style 9 调性因子（dig-scoring.md §8）

### 22.1 barFactor 公式

```
barFactor = (beats * k / 4) / targetBars
  beats    : 区间 beat 数（lastIndex - firstIndex，0x2c0b47cf8）
  k        : relationship 三态 {0: 0.5, 1: 1.0, 2: 2.0}（0x2c0b70348 起的 ×0.5/×1/×2）
  targetBars: 目标小节数，未指定时默认 8（0x2c0b6ffcc csel x22, 8, x9, eq）
```

- 与 And-Mix C 的 `bar_count / 8.0` 一致（target=8 特例）
- 提示：Java `styleTwelveIncoming()` 的 relationship 方向（0→×2、2→÷2）与 iOS 相反，但语义不同，仅供对齐提醒

### 22.2 style 9 的 factors[1] = 调性兼容（0/1）

`0x2c0b6f358 bl F2 → and w2,w8,#1 → bl 0x2c0b6fe64`；打分体内写入 factors[0]=tempo、factors[1]=调性兼容。**推论**：

- style 9：调性门是**乘性因子**；style 17：**提前返回 0**；style 8/12：无调性约束
- → Kotlin `tonalityGatedStyles` 改回默认 `{9, 17}`

- Kotlin `Scorer` 增 `barFactor()`，`score()` 增参数 `matchedBars / crossing / barRatio`；测试更新

## 23. 第九轮：10.0/1.0 策略归属 + relationship 方向核对（dig-scoring.md §9）

### 23.1 策略目录表（__AUTH_CONST，条目步长 0x90）

| 函数 | base | 归属 |
|---|---|---|
| 0x2c0b79300 | 1.0 | FallbackCrossFade |
| 0x2c0b7ad20 | 1.0 | SmartCrossFade |
| 0x2c0b7c764 | — | SoftSkip（策略实现） |
| 0x2c0b7f1ec | 10.0 | SoftSkip 子评分 |
| 0x2c0b82d18 | 10.0 | 未定（条目无类型描述符） |

⇒ 1.0 是 Fallback/SmartCrossFade 的中性基准（只做 0.001×overlap）；10.0 是 SoftSkip 系子评分基准；**都不是 style base**。Kotlin style base 表不变。

### 23.2 Java relationship 方向「待核」= 不是 bug

- iOS 的三态字节来自**已解码载荷**（结构偏移 +0xA9，全镜像 6 处读取、无计算代码）
- Java `TahoePlanner27.java:433`（`0→/2, 2→*2`）与 `TahoeDuration.java:266` 与 iOS 一致 ✅
- `styleTwelveIncoming`（522）与 `TahoeDuration:218` 方向相反，但算的是 **incoming 区间 span**，不是缩放因子 → 语义不同
- Kotlin `barFactor` 的 `{0:0.5, 1:1.0, 2:2.0}` 保持；枚举命名倾向 `TempoBinaryScaleFactor{half,one,two}`（中置信）

## 24. 第十轮：style 9 的 vocal crossing 因子 + loudness 常量收口（dig-scoring §10 / dig-loudness §13）

### 24.1 style 9 factors[3] = 逐拍人声强度重叠（vocal crossing）

- `0x2c0b71200` 返回 Bool；调用处 `0x2c0b70224 cmp w8,#1; fcsel d14, d11(0.0), d12(1.0), eq` → **true → 因子 0.0；false → 1.0**
- 函数对两端各构造逐拍人声强度序列，交 `0x2c0b516c8`（= And-Mix `TahoeClassificationOverlap.test`）：取 `min(len)`、跳过任一方为 5（无 region 哨兵）、取 `min(a,b)` 的最大值，结果 = `(max != 0 && max != 5)`
- 缺少 structure / vocalActivityMap → 直接返回 1（即因子 0，视为 crossing）
- 这正是 C 参考 6 因子里的 `[3] crossing`（`crossing ? 0 : 1`）

### 24.2 loudness 常量收口

- **incoming −50 dB 阈值在 iOS 27.2.1 不存在**（__const 无 −50/−40/−30 的 double；incoming-region 函数无电平比较）→ 仅 macOS 25G83 的 dead-air 门，复现 iOS 不要加
- **Minimum significant duration delta = 2.0 s**：`0x2c0b7a560 mov x8,#0x4000000000000000` 立即数（升格为证实）
- **skipped-beat 阈值 = 2** 确认（`0x2c0b81b6c mov w8,#2`）
- 方法学：`0x2c0bec398` 不是常量槽，而是 **os_log 参数缓冲的 4 字节 prefix**（`ldr d0; str s0,[x0]; stur arg1,[x0,#4]; strh #0x800; stur arg2,[x0,#0xe]`）——之前把它当阈值槽查找是误解

- Kotlin：`LoudnessModel.vocalCrossing()`；`Scorer.score(..., crossing=)` 文档化为 vocal crossing


## 25. 2026-12-17 增补：决策链同步 + macOS 26B131 对照 + genre 数据现实

本次同步（与客户端 am-client automix 模块对齐）新增三份文档与实现，正文不改既有 §1–§24 结论：

- `docs/planner-27.2.1-rules.md`：native 候选网格/trim/shift、tempo/响度门/leadingVocals/vocal crossing/stability、样式标量（`MappedAutomationValue` = bpm/beat_length/dynamic_beat_length；**纠正**「值也按 rate 映射」的说法不成立）、`RateSchedule`（ts_rate 线性 tag 128）、`FallbackStyle`（A1 fallback/dead-air/gapless，来源 And-Mix 25G83，**非 iOS 27.2.1 原文**——§24.2 已证 −50 dB 阈值不在 24B156）、诊断与 `families/ignoreGenreGate`。
- `docs/dig-genre.md`：genre gate 的 catalog 数据现实（genre id 链含根 `34`；J-Pop/Anime 等只回根；Soundtrack 16 不在 allowed），以及客户端的数据归一化 + `families=[]` 无门 filtered 重试（工程偏离，默认由 adapter 开关控制）。
- `docs/macos-26B131-crosscheck.md`：macOS 27.2.1（26B131）引擎补充——调度层（`Configuration.default=continuous`、`TransitionSchedulingPolicy{stepped(stepDuration), continuous}`、`SteppedSchedule.defaultStepDuration=0.2`、分发函数 0x2b5ef70fc → 0x2b5e7d5ac / 0x2b5e7eb7c / 0x2b5f1326c）、三种时钟与 `PlaybackTime`、`AutomationEffectParameter` 69 项表（`tools/macos27/aep_table.txt`）、`DSPGraph` 默认值、remix reverb 真身 `CLiveRemixerFX_FreezeReverb`→`CPlatinumVerb`（**纠正** remix 用 AUReverb2 的近似；AUX 支路才是 AUReverb2）、`AVAudioMixProcessingEffect` 图驱动与伸缩后推断（中置信）。

未决项（更新 §7 状态）：`AutomationTime`/placement 解析公式与零长度 placement 语义仍**未解**；AVFCore 图与 time-pitch 顺序未证；remix reverb 完整算法仅到骨架级（高/中置信混合）。
