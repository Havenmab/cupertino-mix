> **注意（lead，goal 轮 2）**：本文是第二轮合并的早期报告，部分结论已被后续专项报告取代：
> - 调性 → 见 dig-tonality.md（含 tonalityTag 编码、五度圈表；§10.3 的 style 9 门结论已被 §12 更正）
> - loudness/vocal → 见 dig-loudness.md（ratio 公式、阈值、窗口变体）
> - stability → 见 dig-stability.md（字段、阈值、策略映射）
> - 打分权重 → 见 dig-scoring.md

# tonalityTag 与 loudness / beatStability（dig-tonality / dig-loudness）

证据全部来自 `cache-text/_SonicKit_MusicKit.oslog.txt`（日志格式化字符串，共 348 条）与 `.reflstr.txt`（字段名）。这些字符串就是判定分支的原文。

## 1. 调性（tonalityTag）

日志原文（逐条）：

```
Tonalities are compatible: False. Outgoing tonality not available.
Tonalities are compatible: False. Incoming tonality not available.
Tonalities are compatible: False. Tonalities not identical and melodicness not insignificant.
Tonalities are compatible: True. Tonalities not identical but melodicness insignificant.
Melodicness is insignificant: True.
Melodicness is insignificant: False. Melodicness significant or unknown for both songs.
```

**规则已确定**：`compatible = 两端调性相同 OR melodicness 不显著`。任一端调性缺失 → 不兼容。

配套字段（reflstr）：`tonality`、`melodicness`、`acousticness`、`danceability`、`energy`、`vocalActivity`、`SubjectiveSongAttribute`、`SubjectiveSongAttributeMap`。
另有同族门控日志：`Acousticness is insignificant or unknown: ...` / `Danceability is significant or unknown: ...` / `Genre compatibility: ...`。

**tonalityTag 的取值编码**仍未拿到（只知 Style 9/17 要求 > 0）。可推断：0 = 不可用/不兼容，正值 = 兼容，且 35 个 key 类（KeyModel 输出 1×1293×35）里同调/近调映射到同一 tag。

待解：1) 35 类 → 24 大小调 + 11 个？2) melodicness 的阈值；3) 同调是精确相等还是 circle-of-fifths 距离 ≤ N。

## 2. loudnessRatio

日志原文：

```
Trailing incoming loudness ratio: None. Incoming loudness map not available.
Trailing incoming loudness ratio: None. Region loudness not identified.
Trailing incoming loudness ratio: None. Region loudness not negative. Region loudness = %f.
Trailing incoming loudness ratio: None. Trailing loudness not identified.
Trailing incoming loudness ratio: None. Trailing loudness not negative. Trailing loudness = %f.
Average loudness is significant: False. Average loudness is insignificant. Average loudness = %f. Maximum insignificant average loudness = %f.
Average loudness is significant: False. Fade rate is significant.
Outgoing loudness map duration delta is significant: True. Duration delta = %{public}f. Minimum significant duration delta = %{public}f.
Outgoing loudness region: No samples after last section.
Incoming loudness region: No samples before first section.
Outgoing start sample: Target loudness ceiling not satisfied. Using last sample.
Non-silent outgoing candidate regions: All outgoing candidate regions. Outgoing loudness map not available.
Outgoing loudness is significant: True. Outgoing loudness map not available.
```

**能确定的**：
- loudness 值是**负数**（日志明确拒绝 'not negative'）→ 是 dBFS 或类似的对数刻度；
- 有 map + 时间窗口：`incoming` 取首 section 之前/之内，`outgoing` 取末 section 之后/之内；
- 有 `Average loudness` 与 `Maximum insignificant average loudness` 两个阈值比较 → 存在「显著/不显著」分档；
- 有 `Fade rate is significant` 这一分支 → 淡出速率也参与显著性判定；
- 有 `Target loudness ceiling`（尾部采样目标上限）与 `Duration delta` 最小显著差；
- **ratio 的形式**：由「Region loudness / Trailing loudness」两者都要求为负、且 ratio 为 None 的条件看，ratio 大概是「区域均值 ÷ 尾部均值」或反之（比值 >0，因为两者同号）；具体分子分母仍需看代码。

## 3. beatStability

日志原文：

```
Scaled region: None. Beat stability required but stable scaled bar range not identified.
Shifted region: None. Beat stability required but shifted bar range not identified.
Shifted region: None. Beat stability required but stable shifted bar range not identified.
Matching bar count compatibility: Incompatible. Matching bar count = %ld. Minimum compatible matching bar count = %ld.
Maximum bar count: %{public}ld. Reduced to minimum bar count due to significant outgoing skipped beats.
Outgoing skipped beat count = %{public}ld. Maximum insignificant outgoing skipped beat count = %{public}ld.
```

**能确定的**：beatStability 以「bar range / region」形式存在；样式或策略可以要求稳定区间（`Beat stability required`）；稳定区间缺失时直接放弃该候选；另外存在两个阈值：最小兼容匹配小节数、最大可忽略的 skipped beat 数。

类型元数据里还有：`BeatStabilityMap`、`BeatStabilityMapRegion`、`BeatEvent`、`BeatRange`、`DownbeatEvent`、`DownbeatRange`、`SectionRange`、`SegmentRange`、`UnstructuredStylingRegionPair`。

字段结构未解（swift_meta 的 fieldmd 解析在嵌套类型上取错了 fields 偏移，需要修）；但按命名与 And-Mix 的 StableRange 推断，是「时间区间 + 稳定度」的数组。

## 4. 相关常量（__const 里的 double，已核对）

```
0.16(×1) 0.2(×2) 0.3 0.5(×6) 0.85 1.0(×22) 2 3 7 8 10 12 15 18 20 23 32 40
```

0.16/0.287 已定位到 tempo 闸门调用点（见 dig-tempo）；0.85/0.3/0.2 尚不知归属（可能在显著性/淡出速率/延时比例里）。

## 5. 追加（静态深挖，第二轮）

### 5.1 调性类型：Tonality = (tonic, mode)

- 类型：`Tonality`（字段 `tonic`、`mode`）、`TonalityMode`、`TonalityTonic`、`TonalityMap`（均为 Swift 类型，来自 __swift5_types + reflstr）
- 日志补全了兼容判定分支（比第一轮多出三条）：

```
Tonalities are compatible: True.  Tonalities identical.
Tonalities are compatible: True.  Tonalities not compatible but melodicness insignificant.
Tonalities are compatible: False. Tonalities not compatible and melodicness not insignificant.
Tonalities are compatible: True.  Tonalities not identical but melodicness insignificant.
```

→ 完整规则：**identical OR (TonalityMap 判为 compatible) OR melodicness 不显著**；任一端缺失则 False。

### 5.2 KeyModel 的 35 个类别（来自模型元数据 userDefinedMetadata.configuration）

```
keyClassNames = [ "No Key",
  C, C#, Db, D, D#, Eb, E, F, F#, Gb, G, G#, Ab, A, A#, Bb, B,        // major: 1..17
  Cm, C#m, Dbm, Dm, D#m, Ebm, Em, Fm, F#m, Gbm, Gm, G#m, Abm, Am, A#m, Bbm, Bm ]  // minor: 18..34
noKeyClassIndex = 0 ; majorClassRange = [1,17] ; minorClassRange = [18,34]
sampleRate = 22050 ; audioDurationSeconds ≈ 30 ; outputTimeFrameCount = 1293
```

要点：enharmonic 拼写（C# 与 Db）是**不同**类别；共 17 大调 + 17 小调 + 1 个 No Key。
输入是 22050 Hz 原始波形、30 秒窗口；输出是 1293 帧 × 35 类的逐帧概率。

这解释了为什么 `tonalityTag` 允许「不 identical 但 compatible」：规范名（canonical）之间做映射后，同主音的异名拼写或关系调可以判为兼容。

### 5.3 仍未解

- `tonalityTag`（打分里 >0 的那个整数）与 `Tonality` 的对应关系：它是兼容判定的结果编码，还是从 `Tonality` 派生的索引，尚未确认；
- `TonalityMap` 的具体内容（哪些 tonic/mode 对算 compatible，是否关系大小调、是否有五度邻域），需要定位其构造处。

