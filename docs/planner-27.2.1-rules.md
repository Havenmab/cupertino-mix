# 决策链 27.2.1 细则与 A1 fallback（2026-12-17 同步版）

本页记录 `kotlin/` 在 2026-12-17 同步进 `am-client` 的决策链实现（相对 12-14 骨架），以及它们的依据与置信度。
代码位置：`kotlin/src/main/kotlin/dev/amautomix/automix/planner/`、`scheduler/`、`model/`。参考实现的使用方式见 `docs/` 与 `kotlin/README.md`。

## 1. 候选网格（native candidates）

`AutoMixPlanner.nativeCandidates(info, family, incoming, durationSeconds)`（无可用结构时退回旧的 16 小节/四小节网格，`generateCandidates` 统一入口）：

- **非 lastSection 家族**（`BEAT_MATCHED_DANCE` 17/19、`BEAT_MATCHED_FILTERED_CROSSFADE` 8/9/12）：
  - outgoing 结束在 downbeat：同四拍相位、且位于 `first phrase` 之后（`phraseGridEndCandidates`）；
  - incoming 结束在 **section 边界**（`sectionEndCandidates`，12-14 骨架的 `012b388` 已含此规则）；
  - 窗口长度由 `RecipeBars` / `matchedBars` 约束（最大 16 小节，`custom` 来自 style 的 `duration` 字段）。
- **lastSection 家族**（`BEAT_MATCHED_HIPHOP` 15/18、`BEAT_MATCHED_POP` 16/20）：
  - outgoing 从最后一节起、按四小节相位取（`lastSectionOutgoing`），`minimumOutgoingStart` 来自 `SongTimingBounds`；
  - incoming 取 1..10 小节内的 section 边界（`lastSectionIncoming`），并受 `maximumIncomingEnd` 约束。
- 结构来自 `TransitionInfo`：`downbeats`/`phrases`/`sections`。候选还要过 `stableSuffix`/`intervalsStable`（tempo 段稳定区间，见 §5）。

`SongTimingBounds.fromPlanningDuration`（`PlannerConfig.kt`）按 And-Mix 精确式重写：

```
preferred          = D < 60 ? min(D, 2.0) : max(D - 30, 0) * 0.5
minimumOutgoingStart = D - preferred
minimumOutgoingEnd   = D - min(D, 60)
maximumIncomingEnd   = min(preferred, 60)
```

## 2. 修剪、相位与 relationship

`evaluate` 对每个 (family, style, outgoing, incoming, multiplier) 依次执行：

1. `trimOutgoing(candidate, recipeBars)`：outgoing 窗口裁到末尾 `recipeBars` 小节；
2. `trimIncoming(effectiveOutgoing, incoming, relationshipIndex)`：把 incoming 裁到与 outgoing 在 relationship 下匹配的拍跨度；
   style 12 走 `styleTwelveIncoming`（双 tempo 规则见 §4）；
3. 26B131 bar shift：`shiftBars` —— style 15 outgoing/incoming 各 +1，style 16 incoming +1，style 20 outgoing +2；
4. `fitsPlacement(out, in, input, outDur, inDur)`：两窗与 `maximumIncomingEnd` 等时限约束；
5. `scaledIncoming(candidate, relationshipIndex)`：style 8 的 bar 数取 relationship 缩放后的 incoming 边界（无此边界则用原候选）。

`matchedBars`：整数缩放——relationship 0.5 时 incoming bars / 2、2.0 时 ×2，再与 outgoing 取 min；
`satisfiesMatchedBars` 用 `minimumMatchedBars=4`、`minimumMatchedBarRatio=0.75`。

## 3. 门与打分

- **tempo 门**：`|ln(outBpm) − ln(inBpm·mult)| ≤ threshold`（`TIGHT 0.16` / `EXPANDED 0.287`，mult ∈ {0.5,1,2}）；
  `gateModeFor`: Hiphop/Pop 用 EXPANDED，其余 TIGHT。style 12 要求原 tempo 在 TIGHT 下**不**兼容、EXPANDED 下兼容。
- **outgoing loudness 门**（25G83 `0x27ecc9568`）：`LoudnessProvider.outgoingLoudnessPasses`（默认 true）；
  有整曲曲线时：区间平均响度 > −30 dB 且 |fade rate| < 1.0 dB/s，否则拒绝候选。
- **leadingVocals**：`leadingVocalsFor` 按 incoming 候选起点前 4 拍处的人声 region 判（`LoudnessModel.leadingVocals`，
  strength ≥ 3 且 ≠ 5）；无 region 时退回 `PlannerInput.leadingVocals`；
  `Scorer` 的 vocals 因子 = 0.75 / 1.0。
- **style 9 vocal crossing**（`0x2c0b71200`）：对 lead/follow 按 relationship 取每两拍/每拍的逐拍人声强度序列
  （`LoudnessModel.vocalActivitySequence`），`vocalCrossing` 为真 → 该候选因子 0（否决）；缺 region → 视为不 crossing。
- **bar 因子**：style 8 用 `Scorer.candidateBars(...)`（`BarCompatibility{barCount, matchingEightBars, scaledRatio}`）
  的 `bar_count / 8.0`；其余样式沿用 `barRatio` / 1.0。
- **tonality**：style 9/17 受 `TonalityGate`（`REQUIRE_POSITIVE`：tag ≤ 0 → 0 分）；其余样式只用 vocals/loudness 因子。
- **stability**：`StabilityFilter.isUsable(info, start, end)` 由 `TransitionInfo.beatStabilityMap` 提供（来自 tempo segments）；
  缺省 `ALLOW_ALL`。

`Scorer.score` 汇总 factor 数组后走 `combine(styleId, factors, endpointDifference)`（+0.001×overlap 等见 `dig-scoring.md`）。

## 4. 样式标量（`MappedAutomationValue`，26B131）

27.2.1 的 `MappedAutomationValue{defaultValueForID, id, defaultValue}` 是 JSON 里的**标量值规格**：
`{"parameterName": "bpm"|"beat_length"|"dynamic_beat_length"}` 或 `{"default": N}`（未知 ID 打日志
"Mapped automation value missing. ID = %s."）。在 macOS 26B131 里它在**调度**阶段解析（`TransitionPlanner.transition` →
`DefaultSteppedTransitionScheduler` → style→schedule builder），**不是**按 rate 缩放的值映射。

解析规则（`integration/StyleScalars.kt`；TahoePlanner27.resolveLane / 26B131 eae75c）：

```
regionBpm = round(120 * beatCount / regionSpan) * 0.5      // 本 lane 区域拍网格，不是全曲平均；20..300 之外回落 bpm
beat_length = 60 / regionBpm
dynamic_beat_length = 60 / (regionBpm > 120 ? regionBpm * 0.5 : regionBpm)   // >120 BPM 取半速拍
```

影响：style 15（Hiphop - Delay out，`fx_delay_delay_time = dynamic_beat_length`）在 >120 BPM 曲上要取半速拍；
style 10/16 的 `beat_length` 用区域 bpm（例：1468058171 的 16 拍 / 11.303 s → 85.0，而非全曲平均 84.4）。

## 5. RateSchedule（25G83/27.2.1 的节拍伸缩步进表）

`scheduler/RateSchedule.kt`（588 行，纯 JVM；替换旧骨架里的占位）：

- `beatMatchedRates`：`ratio = multiplier × inIntervals / outIntervals`，`adjustedSpan = inSpan / ratio`，
  `outgoingEndRate = outSpan / adjustedSpan`，`incomingStartRate` 由 `incomingInitial` 在 incoming 窗口上采样到 1.0；
- `ratePlacement(style, outgoing)`：从样式的 Placement 取 rate 窗口（`ts_rate` 放置区间）；
- `resolveStyleRateRamp` / `resolveRateRamp`：rate 曲线（27.2.1 样式为**线性 ramp，curve tag 128**）；
- `generateBoundaries(anchors, preferredStep)` / `prepareLaneAnchors`：0.2 s 网格边界（`StepSchedule` 同源）；
- `mapPoint`/`mapSongPoint`/`stretchedAtSong`/`songAtStretched`/`measureStretchedSpan`/`packSteps`/`playbackRate`：
  线性 ramp 的闭式积分与反函数、步进打包（`TimeStretchingStep`）；
- style 8 专用边界：`resolveStyle8Boundaries` / `resolveStyle8CandidateBoundaries` / `buildBeatMatchedSteps`。

来源：And-Mix `apple-schedule/{step_boundaries,step_schedule,dual_schedule,tempo_relationship,fallback_style}.c` + smoke 向量。
**注意**：文件头旧注释说「Not wired into playback yet」，客户端（am-client）已接线到 controller 的双 deck 速率表；本次同步未改注释。

## 6. A1 fallback 层（`FallbackStyle`，来源 And-Mix 25G83/26B131）

`AutoMixPlanner.planWithFallback(input, …)` = `plan(input)` 无胜者时 `fallbackPlan(input, lead, follow, outgoingLoudness, incomingLoudness)`：

- `fallbackRegions`：两曲都 ≥ 2 s 时 outgoing `[D−2, D]`、incoming `[0, 2]`；
- `fallbackGainRamps`：outgoing 1→0（tag 0 = ease-in-0.5，`1 − sqrt(1−u)`），incoming 0→1（tag 64 = ease-out-0.5，`sqrt(u)`）；
  中点值 `sqrt(0.5)`（与 smoke 向量一致）；
- `deadAirRegions(outgoingLoudness, D_out, incomingLoudness, D_in)`：
  - 要求 `|D_out − outgoingLoudness.last().songTime| < 2.0`；
  - outgoing：在末 10 s 内从尾向前找最后一个 `> −30 dB` 的样本作为起点；
  - incoming：在前 10 s 内找第一个 `≥ −50 dB` 的样本作为起点；
  - 区域长 = `min(outgoingRemaining, incomingRemaining)`；
- `gaplessGainRamps`：outgoing 在 dead-air 区域末尾 0.3 s 做 1→0（tag 0），incoming 全程 1（tag 64）；
- 客户端在 dead-air 区域 < 0.3 s 时退回 2 s cross-fade（`MIN_DEAD_AIR_SECONDS`）；策略分：dead-air 2.0 > cross-fade 1.0（沿用 25G83 外层顺序 Beat → Smart → DeadAir → Fallback 的近似）。

**来源与置信度（重要）**：
- 这一层来自 **And-Mix 25G83/26B131（macOS）** 的 `fallback_style`/`tempo_relationship` 等参考，**不是** iOS 27.2.1 的原文；
- 本仓库 `automix-spec.md` §24.2 明确指出 incoming −50 dB 阈值在 iOS 27.2.1（24B156）不存在 → 把 dead-air/gapless 视为
  **macOS-derived adapter 层/兼容策略**；在客户端日志里，当曲尾/曲头确为静音时该 fallback 会挑 `FallbackDeadAir → style 0 (Gapless)`，
  非静音时走 2 s cross-fade（style 1）。是否启用与阈值按 host 需求决定；
- 26B131 的 `FallbackStyle` 注释里引用的地址（`fallback_style.c:165`、`smoke.c:586-595` 等）为 And-Mix 参考行号。

## 7. 诊断与开关（本次一并加入的 API）

- `AutoMixPlanner.plan(input, diagnostics?, families, ignoreGenreGate)` / `evaluate(...)`：
  `diagnostics` 收集每个 (style,family) 的 `stability= tempo= trim= place= loud= bars= score=` 拒绝计数与末尾 `families=… outGenres=… inGenres=… tonality=… trailingLoudness=…`；
- `families` / `ignoreGenreGate`：只跑指定 family 并跳过流派门（配合 `ReferenceAdapter` 的 `families=[]` 兜底重试，见 `dig-genre.md`）；
- 默认调用（不带新参数）与原骨架完全兼容。
