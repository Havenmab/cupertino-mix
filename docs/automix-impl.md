# AutoMix 复现 —— 合并实现规格（iOS 27.2.1 + And-Mix 交叉验证版）

三个来源：**iOSS** = 本机 iOS 27.2.1 系统文件（JSON / DSP / 元数据 / 日志字符串）；**AM** = And-Mix（macOS 26B131 逆向）；**一致** = 两边吻合。

## 数据模型

```
TransitionInfo(track):  beats[] downbeats[] phrases[] sections[] beatStabilityMap
                       averageTempo beatsPerBar expectedStereoDuration
                       expectedSpatialDuration endOffsetInMilliseconds
Candidate:             firstIndex lastIndex start end relationship(0.5|1|2)
StyleDef:              id name offset{relative,offsetSeconds} duration(bars)
                       instructions{outgoing[],incoming[]}
Automation:            parameterId startTime endTime startValue endValue interpolation
```

## Stage 0 —— 候选生成

- 下行曲：从末尾 16 小节窗口里枚举 downbeat 对齐区间；HipHop/Pop 族改用 `lastSection` 网格，其余用 `firstPhraseStartDownbeat` 网格（**AM**）
- 上行曲：同样枚举，但受 `maximumIncomingEnd` 约束
- 有效区间边界由 `SongTimingBounds.fromPlanningDuration(D)` 给出（**AM** 注释 0x27ecb9740）：
  `D >= 60 → minimumOutgoingStart = max(0, D-30) * 0.5；D < 60 → min(D, 2.0)`

## Stage 1 —— 四族流派门控（**AM**，与 iOS 的 strategy 名一一对应）

| 族 | 允许流派 | 样式 | 网格 |
|---|---|---|---|
| BeatMatchedDance | {17} | 17, 19 | firstPhraseStartDownbeat |
| BeatMatchedFilteredCrossFade | 52 个白名单，89 个黑名单；且两端不能同为 Pop | 8, 9, 12 | firstPhraseStartDownbeat |
| BeatMatchedHipHop | {15, 18} | 15, 18 | lastSection |
| BeatMatchedPop | {14} | 16, 20 | lastSection |

## Stage 2 —— 配对约束

1. 小节数 `bars = recipeBars(styleId)`：优先取样式表 `duration`，缺失时回退 `{5:2, 15/16/18/20:4, 13/14:10, 12/17:16, default:8}`（**AM**）
2. 速率关系 `mult ∈ {0.5, 1, 2}`，由 `windowRelationship(leadPeriod, followPeriod, followBars)` 判定
3. 节奏兼容闸门：紧阈值 `0.16`，扩展阈值 `0.287`；Style 12 用扩展值且比较**缩放后**的 BPM（**AM**）
4. 匹配小节数 `matchedBars = matchedBarCount(...)`：
   - HipHop / Pop：要求 `matchedBars / outBars >= 0.75`（0x2b5eb7978）
   - 其余：要求 `matchedBars >= min(bars, 4)`（错配时不硬塞，例如 16 小节塞进 5 小节直接丢弃）
5. 调性：Style 9 与 17 要求 `tonalityTag > 0`，否则 **score = 0**（直接淘汰）
6. 位置合法性 `fitsPlacement`：下行区间必须在 `[minOutgoingStart, leadDuration]`，上行结束不得越过 `min(followDuration, maximumIncomingEnd)`

## Stage 3 —— 打分（**AM**，附 macOS 地址）

```
base = 100.0                      // 默认
     = 50.0                       // Style 9
     = 20.0                       // Style 8 / 12
product = base * (leadingVocals ? 0.75 : 1.0) * (loudnessRatio ?? 1.0)
score   = product > 0 ? product + 0.001 * (outgoing.end - incoming.end) : product

// 特例
Style 17: 75.0 * loudnessRatio  + 0.001 * endpointDiff   // 不计 vocals
Style 19: 17.0 * (leadingVocals ? 0.75 : 1.0) + 0.001 * endpointDiff   // 不计 loudness
```

## Stage 4 —— 确定性选择（**AM**，对应 iOS 的 HashCalculator + CandidateSelector）

```
seed  = DJB2( round(outExpectedMs) + "" + round(inExpectedMs) )   // 5381 起始，h*33+b
cands = 所有 score > 0 的候选，按 score 降序
total = Σ round(score * 1000)          // 毫点整数，避免浮点漂移
draw  = unsigned(seed) mod total
依次 draw -= round(score*1000)，首次 < 0 即选中
```

## Stage 5 —— 调度与参数展开（**一致**）

- placement：`relative == 1 ? end + offset : start + (end - start) * relative + offset`
- 标量：`bpm` / `beat_length = 60/bpm` / `dynamic_beat_length`；BPM 有效窗口 20–300，越界回落 120
- 曲线：linear `t`｜ease-in-0.5 `1-sqrt(1-t)`｜ease-in-2 `t²`｜ease-in-4 `t⁴`｜ease-out-0.5 `sqrt(t)`｜ease-out-2 `1-(1-t)²`｜ease-out-4 `1-(1-t)⁴`
- 步进网格：`DEFAULT_STEP_SECONDS = 0.2`，边界生成规则「还剩两步才补格点，最后一段保留终点」→ `0.0 → 0.5` 展开为 `0.0, 0.2, 0.5`

## Stage 6 —— DSP

图：Input → Gain → AURemixFX → Filter → HP → LP →（干路 Gain3 / FX 路 Delay → Reverb → HP2 → LP2 → Gain4）→ Mixer → Out
参数：out_gain、ts_rate、lp_cutoff_freq、hp_cutoff_freq、send_mixer_gain、fx_mixer_wet、fx_reverb_dry_wet、fx_reverb_*_decay_time、fx_reverb_min_delay_time

## 取舍表

| 项 | iOS 证据 | And-Mix | 结论 |
|---|---|---|---|
| 24 条样式数据 | `TransitionStyles.json` | 同文件 sha256 一致 | **一致，直接抄** |
| 每样式小节数 | JSON `duration` | 优先读 catalog，回退表 | **取 JSON** |
| `incomingMinBars` 16/16/9/9 | 无对应字段 | AM 独有 | **存疑**，与 JSON 的 4/4 冲突，建议弃用改由 recipeBars 驱动 |
| 打分权重 | 无 | 有，附地址 | **取 AM** |
| 选择算法 | 仅知 HashCalculator/CandidateSelector 类型名 | 完整 DJB2 + 毫点轮盘 | **取 AM** |
| 曲线与 placement | JSON 只给名字 | 给出公式 | **取 AM**（与 JSON 语义一致） |
| 秒数上限（10/12s） | 仅从常量池推测 | 未使用 | **弃用**，改由小节数控制 |


## Tempo 闸门（已定论，见 dig-tempo.md）

度量是**自然对数域**的差，不是比值差、也不是 log2：

```
dist = |ln(BPM_lead) - ln(BPM_follow * 2^k)|,  k in {0,1,2}  (乘数 0.5/1/2)
compatible  <=>  dist <= 0.16（紧）或 <= 0.287（扩展）
```

- 证据：比较函数 `0x2c0b47118` 里 `fdiv 60/x`（周期→BPM）→ 调 libm `log`（经 island 到 libsystem_m，字面量 = ln2）→ `fabs/fcmp`；八度表在 `0x2dd7bd000+0xf48`，值 `00 01 02`。
- tag 编码：`0xFC` = 不兼容；兼容 = `0x80|k`（需要拉伸）或精确相等时裸 `k`。
- 倍率边界：紧 [0.85214, 1.17351]，扩展 [0.75051, 1.33242]。
- 交叉验证：107→131 时 ln=0.2024（扩展通过），log2=0.2920（> 0.287 会被误拒）。

## 调性兼容（规则已定，编码未定）

来自 oslog 原文：`compatible = 两端调性相同 OR melodicness 不显著`；任一端缺失 → 不兼容。`tonalityTag` 的数值编码仍未解。

## 仍需你确认的 4 个点

1. `0.16` / `0.287` 的定义：是 `|ratio-1|` 还是 `|log2 ratio|`？AM 在 native 层，Java 侧看不到
2. `tonalityTag` 的编码（>0 表示兼容，具体取值含义未知）
3. `loudnessRatio` 的采样窗口与归一化（`trailingLoudnessRatio(loudnessMap, ...)` 在 native）
4. `beatStabilityMap` 如何参与候选过滤（iOS 有该类型，AM 用 `StableRange` 近似）
