# dig-loudness.md —— iOS 27.2.1 AutoMix：loudnessMap 采样与 trailingLoudnessRatio / vocalMap 阈值

任务：task-6（第二轮深挖，loudness 部分）。证据主体是 cache-text/_SonicKit_MusicKit 的反汇编（/tmp/ma.asm，364890 行）、_SonicKit_MusicKit.oslog.txt / .reflstr.txt / .types.txt，以及 macOS 26B131/25G83 的参考实现 And-Mix/stage2/android/src/*.java（含其逆向地址注释）。所有地址都是 _SonicKit_MusicKit 的 vmaddr。

置信度标注：**[证实]** = 反汇编/日志/常量直接可见；**[高置信推断]** = 结构已证实、具体取值或语义靠上下文唯一化；**[推断]** = 有旁证但未闭环。

---

## 0. 结论摘要

1. **[证实] trailingLoudnessRatio = meanLoudness(region) / meanLoudness(trailing)**，两个均值都是「区间内所有 LoudnessSample 的 value 的算术平均」，且两个均值都必须 **< 0**（负值），否则返回 nil。
   证据：0x2c0b62520-0x2c0b6253c（fdiv d0, d9, d0；d9 = region 均值、d0 = trailing 均值）、0x2c0b4203c（sum/count）。
2. **[证实] loudness 是负值 dB 标量，均值是 dB 的算术平均（不是功率平均）**；显著性阈值 **-30.0 dB**，淡出速率阈值 **1.0**（dB/s 量纲）。
   证据：0x2c0b41a70 fmov d1,#-30.0；0x2c0b4199c fmov d1,#1.0 + fabs；与 And-Mix 的 MIN_AVG_LOUDNESS=-30.0 / MAX_FADE_RATE=1.0 完全一致。
3. **[证实] 两个窗口是「同一基准窗口内的归一化区间」**：region = [a, a+b]，trailing = [a+b, a+b+c]，再由 0x2c0b62620 线性映射成绝对 songTime：t = start + f*(end-start)。7 个打分调用点里 5 个传 (a,b,c)=(0,1,1)（=整个窗口 + 紧随的等长尾窗）。
   证据：0x2c0b621b0 fadd d10,d9,d10；0x2c0b62330 fadd d1,d10,d8；0x2c0b62620（fmul d1,d9,d0 / fmul d2,d8,d0 / fadd d0,d10,d1 / fadd d1,d10,d2）；调用点常数见 §5。
4. **[高置信推断] 基准窗口 = 该 song 的「可用/过渡区间」（songTimeRange 类属性）**，样本区间端点是闭区间 [t0,t1]；region=[0,1] 即整窗，trailing=[1,2] 是紧接着的等长一段。窗口属性由协议 witness 取（由一个 enum 标志 [obj+0x50] 切换两种取法），具体字段名未闭环。
5. **[高置信推断] loudnessMap 的采样间隔来自分析数据自带的 samplingFrequency**（LoudnessCurve{value: [Float], samplingFrequency: Double}；CodingKey 字符串 samplingFrequency 在 0x2c0c113e0，解码点 0x2c0ad1cac / 0x2c0ad1d60），即 songTime_i ≈ i / samplingFrequency，等价于 And-Mix 的 loudnessFrequency(sampleCount,durationMs) = sampleCount/duration。iOS 里**没有**把窗口切成固定 0.5 s / 每拍的常量 **[证实]**；fs 的具体数值未拿到 **[推断]**。
6. **[证实] vocalMap 不是采样序列，而是「区间 + 强度」列表**：VocalActivityMap{regions,[songTimeRange, vocalActivity{kind,strength}]}；significant = strength >= 3 && strength != 5；leadingVocals = 存在 significant 区间且其 start <= 参考时刻。
   证据：0x2c0b618c4 cmp w19,#3; b.lo <false>；0x2c0b617e0 cmp w19,#5；与 And-Mix TahoeVocalActivity.significant 一致。
7. **[证实] 同一条 loudnessMap 的另一组消费者（outgoing 侧闸门）**：平均响度 > -30 dB、|fadeRate| < 1.0、最短 2.0 s、起点回看上限 10.0 s、目标响度上限（"Target loudness ceiling"）。见 §8。

---

## 1. 证据来源与方法

- 反汇编：llvm-objdump -d --no-show-raw-insn cache-text/_SonicKit_MusicKit > /tmp/ma.asm（本次直接用现成文件，364890 行）。
- 日志串在 __oslogstring、字段名在 __swift5_reflstr、类型名在 __swift5_types；本次写了三个可复跑的小工具：
  - dig/addr.py：VA → (section, fileoff, string)；
  - dig/asm.py：解析 /tmp/ma.asm，adrp/add 成对求目标 VA，给出 xref；
  - dig/dumpc.py：反汇编窗口 + 自动把 adrp+ldr 的 __const double 解析成数值。
- 参考实现：And-Mix/stage2/android/src/TahoeSmartCrossFade.java（25G83 逆向，含 0x27ec... 地址注释）、TahoeDuration.java（native 签名）、TahoeVocalActivity.java、TahoeClassificationOverlap.java、TahoePlanner27.java。

### 1.1 loudness 相关日志串（VA → 原文）

| VA | 原文 |
|---|---|
| 0x2c0c1af10 | Trailing incoming loudness ratio: None. Incoming loudness map not available. |
| 0x2c0c1af60 | Trailing incoming loudness ratio: None. Region loudness not identified. |
| 0x2c0c1afb0 | Trailing incoming loudness ratio: None. Region loudness not negative. Region loudness = %f. |
| 0x2c0c1b010 | Trailing incoming loudness ratio: None. Trailing loudness not identified. |
| 0x2c0c1b060 | Trailing incoming loudness ratio: None. Trailing loudness not negative. Trailing loudness = %f. |
| 0x2c0c187c0 | Average loudness is significant: False. Average loudness not identified. |
| 0x2c0c18810 | Average loudness is significant: False. Average loudness is insignificant. Average loudness = %f. Maximum insignificant average loudness = %f. |
| 0x2c0c188a0 | Average loudness is significant: True. |
| 0x2c0c188d0 | Average loudness is significant: False. Fade rate is significant. |
| 0x2c0c1dd20 / 0x2c0c1dd60 | Incoming loudness region: No samples within first section. / No samples before first section. |
| 0x2c0c1dda0 / 0x2c0c1dde0 | Outgoing loudness region: No samples after last section. / No samples within last section. |
| 0x2c0c1ce60 | Outgoing start sample: Target loudness ceiling not satisfied. Using last sample. |
| 0x2c0c1cec0 | Outgoing loudness map duration delta is significant: True. Duration delta = %{public}f. Minimum significant duration delta = %{public}f. |
| 0x2c0c1b0c0 .. 0x2c0c1b260 | Leading incoming vocal activity ... 一族（见 §7） |

### 1.2 日志串 → 调用点（xref）

Trailing incoming loudness ratio 一族的 5 个 xref 全落在一个函数体里（0x2c0b62090 – 0x2c0b6261c，即 trailingLoudnessRatio 的 getter）：

    0x2c0b6227c -> 0x2c0c1af60  Region loudness not identified
    0x2c0b622fc -> 0x2c0c1af10  Incoming loudness map not available
    0x2c0b623dc -> 0x2c0c1b010  Trailing loudness not identified
    0x2c0b6249c -> 0x2c0c1afb0  Region loudness not negative. Region loudness = %f
    0x2c0b625c4 -> 0x2c0c1b060  Trailing loudness not negative. Trailing loudness = %f

---

## 2. 数据模型（__swift5_reflstr 字段顺序给出）

    SmartTransitionSongData:
        structure, vocalActivityMap, loudnessMap, tonality, acousticness,
        danceability, melodicness, ...            (reflstr 行 780-800)
    LoudnessMap            : { sampleRange }                        (行 656)
    LoudnessSampleRange    : { samples }                            (行 659)
    LoudnessSample         : { value, songTime }                    (行 657-658，2×Double)
    VocalActivityMap       : { regions, songTimeRange, vocalActivity }    (行 775-799)
    VocalActivityMapRegion : { songTimeRange, vocalActivity{kind, strength} }
    VocalActivityKind      : singing | speech | rapping              (行 787-789)
    VocalActivityStrength  : veryLow | low | medium | high | veryHigh (行 790-794)
    音频分析属性（分析 JSON）:
        loudness, loudnessCurve, samplingFrequency, value, frequency    (行 254 / 262 / 283-284)

- **[证实]** 采样条目是 (value, songTime) 两个 Double。And-Mix 注释同向印证：The native loudness map stores level first and timestamp second（TahoeSmartCrossFade.java:354）。
- **[证实]** value 为负值 dB：日志在 not negative 分支里打印 %f；And-Mix 用 level > -30.0 判「非静音」。
- **[证实]** 类型表里还有 Loudness / LoudnessValue / SampledValues（_SonicKit_MusicKit.types.txt），说明 LoudnessSampleRange 之下还有一层「值序列」抽象；均值函数作用在值数组上（0x2c0b4203c 直接按 8 字节步长读 Double）。

---

## 3. 采样率 / 窗口 / 归一化

### 3.1 归一化：dB（负值），均值 = dB 的算术平均  [证实]

0x2c0b4203c（average: [Double] -> Optional<Double>）：

    2c0b42050: ldr  x19,[x0,#0x10]      ; count
    2c0b42054: cbz  x19, <nil: w1=1>
    2c0b42070: ldr  d0,[x10,x9,lsl #3]  ; 循环累加 values[i]
    2c0b42078: fadd d8,d8,d0
    2c0b420a0: ucvtf d0,x19
    2c0b420a4: fdiv d0,d8,d0            ; mean = sum / count
    2c0b4209c: mov  w1,#0                ; .some

阈值（0x2c0b41800-0x2c0b41d18 是「average loudness 显著性 + fade rate」函数）：

    2c0b41994: and  x8,x0,#0x7fffffffffffffff   ; fabs(slope)
    2c0b4199c: fmov d1,#1.00000000
    2c0b419a0: fccmp d0,d1,#0x8,ne
    2c0b419a4: b.ge 0x2c0b41b20                 ; -> "Fade rate is significant"
    2c0b41a64: fmov d0,x23                      ; average loudness
    2c0b41a70: fmov d1,#-30.00000000
    2c0b41a74: fcmp d0,d1
    2c0b41a78: b.le 0x2c0b41bd0                 ; <= -30 -> "Average loudness is insignificant"

→ significant(averageLoudness) = averageLoudness > -30.0；fadeRateSignificant = |slope| >= 1.0。slope 是最小二乘拟合（0x2c0b41800-0x2c0b4184c 尾部可见 (n*Σty-ΣtΣy)/(n*Σt²-(Σt)²)）。
与 And-Mix 25G83（0x27eccda1c / 0x27eccdc3c）的 -30.0 / 1.0 数值一致 → 跨版本稳定。

### 3.2 采样间隔：数据自带 samplingFrequency，不是固定 0.5 s / 每拍  [高置信推断]

- **[证实]** samplingFrequency 存在于本镜像 __cstring（0x2c0c113e0），是该分析 payload 的 CodingKey，解码点 0x2c0ad1cac / 0x2c0ad1d60；同组字符串还有 loudness / loudnessCurve（0x2c0c10ff0 处是 "fades,loudnessCurve"）。
- **[证实]** 反汇编里没有任何「固定步长切窗」的常量参与 LoudnessMap 构造；ratio 的窗口完全由入参 + 窗口属性决定（§4/§5）。
- **[高置信推断]** LoudnessMap 由分析曲线生成：songTime_i = i / samplingFrequency（等价于把 count 个样本均分到 duration：time_i = i * duration/count）。And-Mix 侧对应 native buildLoudnessMap(Float[] values,int count,long durationMs,ByteBuffer out) 与 loudnessFrequency(int sampleCount,long durationMs)（TahoeDuration.java:342 / 958），单条 16 字节 = 2×Double，与 iOS LoudnessSample{value,songTime} 同构。
- **[推断]** 曲线的产生者是 MusicUnderstanding 的 LoudnessAnalyzer / LoudnessProvider / LoudnessResult（MusicUnderstanding.types.txt；oslog "Loudness Analyzer failed to process audio buffer: %@"；reflstr _loudnessResults / loudnessContinuation）。hop 决定 sampleCount，但 iOS 镜像没写死 hop，故 fs 由 payload 决定。

对复现的影响：ratio 只取窗口内样本均值，fs 越大均值越平稳；窗口 ≥ 1 s 时 fs ≥ 5 Hz 就足以复现到 ±0.5 dB 量级。建议默认实现按 fs = 10 Hz（0.1 s/样）重采样，并把 fs = 1/samplingFrequency 作为注入点。

---

## 4. trailingLoudnessRatio 的算法（逐段反汇编）

函数 0x2c0b62090 – 0x2c0b6261c。寄存器层签名：(x0 = songData/self, d0 = a, d1 = b, d2 = c) -> (x0 = ratio 位模式, w1 = 0/1)，w1=1 表示 .none。

    0x2c0b620dc..0x2c0b62180  取 self 的 loudnessMap（协议 witness + Optional 解包；[self+0x50] 是窗口枚举标志）
    0x2c0b62184..0x2c0b621ac  取 map；nil -> log 0x2c0c1af10 "Incoming loudness map not available" -> .none
    0x2c0b621b0  fadd d10, d9, d10        ; end = a + b
    0x2c0b621b4  fcmp d9, d10 ; b.hi -> brk（a > end 直接 trap）
    0x2c0b621d0  bl 0x2c0b62620(self, a, end)   ; -> 绝对区间 (t0,t1)
    0x2c0b621ec  bl 0x2c0b41f9c                ; 取区间内样本 -> 值序列
    0x2c0b62200  bl 0x2c0b4203c                ; 均值 -> Optional<Double>（x26）
    0x2c0b62218  b.ne 0x2c0b62324              ; w21==1(.none) -> log 0x2c0c1af60 "Region loudness not identified"
    0x2c0b62324  fmov d9, x26                  ; d9 = regionLoudness
    0x2c0b62328  fcmp d9, #0.0 ; b.pl 0x2c0b62420  ; >=0 -> log 0x2c0c1afb0 "Region loudness not negative. Region loudness = %f"
    0x2c0b62330  fadd d1, d10, d8              ; end2 = end + c
    0x2c0b62348  bl 0x2c0b62620(self, end, end2)
    0x2c0b6237c  b.ne 0x2c0b62520              ; w19==1(.none) -> log 0x2c0c1b010 "Trailing loudness not identified"
    0x2c0b62520  fmov d0, x24                  ; d0 = trailingLoudness
    0x2c0b62524  fcmp d0, #0.0 ; b.pl 0x2c0b62550 ; >=0 -> log 0x2c0c1b060 "Trailing loudness not negative ..."
    0x2c0b62530  mov w1, #0
    0x2c0b62534  fdiv d0, d9, d0               ; ratio = regionLoudness / trailingLoudness
    0x2c0b62538  fmov x0, d0
    0x2c0b6253c  b 0x2c0b624f8                 ; 返回 .some(ratio)

区间 → 时间映射（0x2c0b62620，入参 (x0=self, d0=f0, d1=f1) -> (d0=t0, d1=t1)）：

    2c0b62644: ldrb w8,[x0,#0x50] ; cmp w8,#1 ; b.ne 0x2c0b62668
        flag==1: 取 (start,end) 两次；断言 end >= start
        flag!=1: 取一个 SongTimeRange（0x2c0bb4bc0 返回 (d0,d1)，内部断言 d9>=d8）
    2c0b62694: fmul d1, d9, d0     ; span
    2c0b62698: fmul d2, d8, d0
    2c0b6269c: fadd d0, d10, d1    ; t0 = start + f0*span
    2c0b626a0: fadd d1, d10, d2    ; t1 = start + f1*span

样本筛选（0x2c0b41f9c）是**闭区间**过滤：0x2c0b41fd0 fcmp d0,d9 ; fccmp d8,d0,#8,pl ; b.mi <skip> → 仅当 start <= sample.songTime <= end 时保留。

**伪代码（等价实现，Swift 风格）**

    func trailingLoudnessRatio(_ a: Double, _ b: Double, _ c: Double) -> Double? {
        guard let map = songData.loudnessMap else { log("map not available"); return nil }
        let w = windowRange(of: songData)          // (start, end)，见 §5 讨论
        let span = w.end - w.start
        func t(_ f: Double) -> Double { w.start + f * span }

        let region = map.samples(in: t(a)...t(a + b)).map { $0.value }
        guard !region.isEmpty else { log("region not identified"); return nil }
        let regionLoudness = region.mean
        guard regionLoudness < 0 else { log("region not negative (regionLoudness)"); return nil }

        let trailing = map.samples(in: t(a + b)...t(a + b + c)).map { $0.value }
        guard !trailing.isEmpty else { log("trailing not identified"); return nil }
        let trailingLoudness = trailing.mean
        guard trailingLoudness < 0 else { log("trailing not negative (trailingLoudness)"); return nil }

        return regionLoudness / trailingLoudness   // 不是 [0,1] 归一化，可 >1 也可 <1
    }

**容易踩坑**
- ratio 是两个负 dB 均值之比：region 更响（|region| 小）时 ratio < 1；trailing 更响时 ratio > 1。它不是「dB 差」，也不是 [0,1] 分数 **[证实]**。
- 端点闭区间，且两端都可能为空（例如歌曲尾部不足 c 段）。
- 空区间 / 非负值 / NaN → nil，调用方按 ?? 1.0 处理（见 automix-impl.md：product = base*(vocals?0.75:1)*(ratio ?? 1.0)）。
- fcmp + b.pl 的语义：>= 0（含 +0）都判非法；NaN 也走 pl 分支被拒。

---
## 5. 三个窗口参数与全部调用点

bl 0x2c0b62090 共 7 处（都在打分/候选评估区 0x2c0b6a3xx - 0x2c0b78axx）：

| 调用点 | (d0,d1,d2) | 备注 |
|---|---|---|
| 0x2c0b6a384 | (0.0, 1.0, 1.0) | 打分 base=100/50/20 那条路径 |
| 0x2c0b70254 | (0.0, 1.0, 1.0) | 同上 |
| 0x2c0b703d0 | (0.0, 1.0, 1.0) | 前面另算的 d14 是别的因子，非本函数入参 |
| 0x2c0b70890 | (0.0, 1.0, 1.0) | 同函数里可见 fmov d0,#0.75（vocals 惩罚） |
| 0x2c0b75338 | (0.0, 1.0, 1.0) | |
| 0x2c0b75918 | d0 = *(0x2e27cdfe8)（外部镜像的全局 double）, 1.0, 1.0 | **[推断]** 非常量起点（可能来自配置/策略） |
| 0x2c0b78a2c | d0 = -0.25 * (int)x27, 1.0, 1.0 | 起点为负的整数比例；x27 是该函数入口保存的整数参数（可能是候选区间的拍数/样本数） |

**解读**：(0,1,1) = 「整个基准窗口 vs 紧随其后的等长窗口」。这解释了日志为什么把第一个窗叫 Region loudness、第二个叫 Trailing loudness，也解释了 ratio 名字里的 "Trailing incoming"（incoming 区段与它后面的尾段之比）。两个非常量调用点说明接口本身是通用的（可任意偏移/长度），默认路径就是 (0,1,1)。

**[高置信推断] 基准窗口是什么**：函数开头通过协议 witness（autda ... #0x2e3f 后 blraa）从 self 取一个「时间范围/时长」属性；在 0x2c0b62620 里按 [obj+0x50] 的 enum 分支走两种取法（一种 (start,end) 两个 getter：0x2c0bb4960 / 0x2c0bb4a40；一种是 SongTimeRange + 单独 duration：0x2c0bb4bc0 / 0x2c0b3f8d8）。结合 reflstr 里 songTimeRange / outgoingSongTimeRange / incomingSongTimeRange 与打分上下文，最可能是 **incoming（scaled）候选区间或该 song 的分析覆盖区间**。未闭环：属性名没拿到。

---

## 6. 它在打分里的位置（与 automix-impl 对齐）

- 只作为**乘性因子**出现在 product = base * (vocals?0.75:1) * (ratio ?? 1.0)，以及 Style 17 的加性项 75.0 * ratio。
- ratio 的绝对尺度直接放大分数：dB 均值之比大致落在 0.3–3（±10 dB ≈ 0.5–2），与 base=20/50/100 同量级 → 说明这是有意的「响度延续性」奖励项：尾段比区段更响 → ratio>1 → 加分。
- 复现时如果把 ratio 当成「dB 差归一化到 [0,1]」会整体偏小一个数量级，务必按比值实现。

---

## 7. vocalMap / leadingVocals 阈值  [证实]

**不是采样序列**：VocalActivityMap{regions: [region]}，region = songTimeRange + vocalActivity(kind, strength)。因此不存在「vocalMap 采样率」，只有区间与强度。

leadingVocals 判定（函数区 0x2c0b61400 - 0x2c0b61a80；日志 0x2c0c1b0c0..0x2c0c1b260）：

    2c0b617e0: cmp w19, #0x5        ; strength == 5 -> 拒绝（alternate/unknown 桶）
    2c0b618c4: cmp w19, #0x3        ; strength < 3 -> 拒绝
    2c0b618c8: b.lo <return false>

规则（与 And-Mix TahoeVocalActivity.significant / leading 逐字对齐）：

    significant(region) = strength >= 3 && strength != 5        // veryHigh(=5 桶) 被排除
    leadingVocals(regions, tRef) = ∃ region: significant(region) && region.start <= tRef
    tRef = 候选的「最后一个 leading beat」时刻（日志 0x2c0c1b2c0 "Last leading beat not identified"）

- VocalActivityStrength 是 5 档枚举（veryLow/low/medium/high/veryHigh，rawValue 0..4）；取值 5 是额外的「未知/alternate」桶，**必须排除**（And-Mix 原文：strength 5 is an alternate/unknown bucket and is excluded）。
- 日志 "Leading vocal activity strength = %s" 打印枚举名字符串（%s 而非 %f），证实 strength 是离散枚举。
- 其余日志（Incoming song structure not available / Incoming vocal activity map not available / Leading song time range not identified）都是 nil 前置条件：vocalMap 或结构缺失 → leadingVocals=false（不惩罚）。
- 打分端只看 leadingVocals（*0.75）；Style 19 不计 loudness、Style 17 不计 vocals（见 automix-impl.md）。

---

## 8. 同一条 loudnessMap 的其它消费者（outgoing 侧闸门，实现参考）

| 语义 | 常量 / 证据 | 置信度 |
|---|---|---|
| 平均响度显著（非静音） | > -30.0 dB（0x2c0b41a70）；日志 0x2c0c18810 | 证实 |
| 淡出速率显著 | \|slope\| >= 1.0（0x2c0b4199c）；slope = 时间-电平最小二乘斜率 | 证实（数值），单位 = 高置信推断 |
| 最短可截断时长 | 2.0 s（0x2c0b7a3d0 fmov d0,#2.0）；对应 And-Mix MIN_TRUNCATED_SECONDS=2.0 | 高置信推断 |
| outgoing 起点回看窗 | 10.0 s（0x2c0b7a640 fmov d0,#-10.0；循环用 sample.songTime 与 max(start-10,0) 比较，0x2c0b7a674 ldr d0,[x8,#0x8] 取的正是第二个 Double=songTime） | 高置信推断 |
| Target loudness ceiling | 选 outgoing 起点样本时达不到「目标响度上限」则退回最后一个样本（日志 0x2c0c1ce60）；上限常量本次未闭环 | 推断 |
| duration delta 显著性 | Duration delta vs Minimum significant duration delta（0x2c0c1cec0），用首末样本 songTime 差 | 推断（阈值未取到） |

这些闸门与 ratio 共用同一份 LoudnessSample{value,songTime}，实现时建议统一成一个 LoudnessMap 工具类（见 §10）。

---

## 9. 与 And-Mix（macOS 25G83/26B131）对照

| 概念 | iOS 27.2.1（本报告） | macOS 参考（And-Mix） | 一致性 |
|---|---|---|---|
| 样本结构 | LoudnessSample{value, songTime}（2×Double） | TahoeSmartRecipe.LoudnessSample(value, songTime)；注释 level first, timestamp second | 是 |
| 容器 | LoudnessMap{sampleRange} → samples | LoudnessMap(sampleRange) → LoudnessSampleRange(samples) | 是 |
| 平均响度阈值 | -30.0 dB（0x2c0b41a70） | MIN_AVG_LOUDNESS = -30.0（25G83 0x27eccda1c） | 数值相同 |
| 淡出速率阈值 | 1.0（0x2c0b4199c） | MAX_FADE_RATE = 1.0 | 数值相同 |
| 最短时长 | 2.0（0x2c0b7a3d0） | MIN_TRUNCATED_SECONDS = 2.0 | 数值相同 |
| ratio 接口 | (a,b,c) 归一化区间 + 基准窗口 | trailingLoudnessRatio(map,count,hasVocals,start,end)（绝对秒） | 27.x 改了签名，且 iOS 版无 hasVocals 分支（日志里零 vocal 文案） |
| ratio 公式 | mean(region)/mean(trailing)，两者须 <0 | Java 侧是 native，无实现；但日志/阈值同源 | — |
| 人声显著性 | strength>=3 && !=5 | 同（TahoeVocalActivity） | 是 |
| 采样 | 1/samplingFrequency | loudnessFrequency(sampleCount,durationMs) | 同构 |

**版本差异提示**：26B131 的 trailingLoudnessRatio 带 hasVocals；27.2.1 的对应函数入参是 3 个 double，且 5 条日志里没有任何 vocal 分支 → 27.x 把 vocal 影响移到打分端（leadingVocals ? 0.75 : 1）而非 ratio 内部。**[高置信推断]**

---

## 10. 默认实现建议

    const val INSIGNIFICANT_AVG_LOUDNESS_DB = -30.0   // 证实
    const val MAX_FADE_RATE_DB_PER_S = 1.0            // 证实（单位推断）
    const val MIN_TRUNCATED_SECONDS = 2.0             // 高置信
    const val OUTGOING_START_LOOKBACK_S = 10.0        // 高置信
    const val LOUDNESS_FS_DEFAULT_HZ = 10.0           // 推断；真实值来自 payload.samplingFrequency

    data class LoudnessSample(val value: Double, val songTime: Double)   // 顺序与 native 一致

    class LoudnessMap(samples: List<LoudnessSample>) {
        val samples = samples.sortedBy { it.songTime }

        /** 闭区间过滤；与 0x2c0b41f9c 一致 */
        fun valuesIn(start: Double, end: Double): DoubleArray =
            samples.filter { it.songTime in start..end }.map { it.value }.toDoubleArray()

        fun mean(start: Double, end: Double): Double? =
            valuesIn(start, end).takeIf { it.isNotEmpty() }?.average()   // 0x2c0b4203c
    }

    /** 0x2c0b62090 的等价实现；window 由调用方给出（默认 = incoming 候选区间） */
    fun trailingLoudnessRatio(
        map: LoudnessMap?, window: ClosedRange<Double>?,
        a: Double = 0.0, b: Double = 1.0, c: Double = 1.0,
    ): Double? {
        if (map == null || window == null) return null
        val span = window.endInclusive - window.start
        fun t(f: Double) = window.start + f * span

        val region = map.mean(t(a), t(a + b)) ?: return null
        if (!(region < 0.0)) return null              // NaN / 0 / 正 都拒绝
        val trailing = map.mean(t(a + b), t(a + b + c)) ?: return null
        if (!(trailing < 0.0)) return null
        return region / trailing                      // 不裁剪到 [0,1]
    }

    // 打分端：
    val factor = ratio?.takeIf { it.isFinite() } ?: 1.0
    val score = base * (if (leadingVocals) 0.75 else 1.0) * factor + 0.001 * endpointDiff

实现注意：
1. **必须保留「区间可空 → 因子 1.0」**，否则歌曲尾部会整体掉分。
2. 均值统计用 dB 值直接平均（不要先转线性功率再平均，也不要先 RMS 再取 log）。
3. 拿不到 samplingFrequency 时用固定 10 Hz 重采样即可；窗口 ≥ 1 s 时误差可忽略。
4. vocal 侧：strength 0..4 映射 veryLow..veryHigh，**额外保留 5 = unknown 并排除**；判据 start <= lastLeadingBeatTime。
5. 不要复用 And-Mix 的 hasVocals 参数（27.x 已移除该分支）。

---

## 11. 未闭环 / 下一步

> **第三轮更新（见 §12）**：L2 / L4 已解决；L1 语义已定（Swift 属性名因符号 redacted 不可得，对实现无影响）；L3 的 ceiling(-30 dB)/回看(10 s)/最短(2 s) 已证实，仅 duration-delta 常量槽未解（默认 2 s）。以下为第二轮时的原始清单。

1. **基准窗口属性名**：0x2c0b62090 开头的协议 witness 调用（autda #0x2e3f → blraa）目标未解析；解析 0x2da54c818 的 metadata cache / 协议表即可对上 reflstr 里的 songTimeRange 类字段名。
2. **samplingFrequency 的实际数值**：需要一份真实 LoudnessCurve payload（MediaPlaybackCore 的 [TransitionInfo] 流程或 Analysis JSON），或用 MusicUnderstanding 的 LoudnessAnalyzer 配置（hopLength/windowLength）交叉验证。
3. **Target loudness ceiling / Minimum significant duration delta 常量**：位于 0x2c0b7a3xx-0x2c0b7a9xx，本次只取到 -10.0 与 2.0；上限值可能在 __const（0x2c0b7a54c 的 ldr d0,[x8,#0x398]）或策略配置里。
4. **两个非常量调用点**（0x2c0b75918 的全局 double、0x2c0b78a2c 的 -0.25*x27）对应的策略：可用 cache-index.tsv 定位 0x2e27cd000 所属镜像后读 0xfe8 常量。
5. beatStabilityMap 已由 task-8（lead）承接，本报告不展开。

---

## 12. 第三轮收尾：L1–L4（task-9）

### 12.0 方法修正：数据段一律走 subcache vaddr mapping

- 本轮所有非 __TEXT 地址（0x2e2... dylddata、其他镜像）都用 `dig/cache2.py`（tonality-digger 的 mapping）读，不再用 carve 镜像的 fileoff：carve 镜像只重算了 __TEXT 内各 section 的偏移，对 dylddata/其它镜像不可用。
- 新增 `dig/imgmap.py`：解析第一个 subcache 的 imagesText 数组（fileoff 0x2d368，4766 项：uuid16 + loadAddress8 + textSize4 + pathOffset4），可把任意 __TEXT 地址归到镜像路径。注意 dylddata/dyldlinkedit 的地址不属于任何镜像，imgmap 对它们会给出"最近的前一个镜像"（会误报），此时以 cache2 的 MAP 为准。
- 副产品：镜像的 LC_SYMTAB 有 3331 项，但**定义符号名全是 "<redacted>"**（3094/3331），其余 237 项是 undef imports（objc/swift runtime）。⇒ 无法从符号表恢复 Swift 函数名，这解释了全程只能靠 oslog 字符串定位。LC_FUNCTION_STARTS 存在，可用于切函数边界。

### 12.1 L1 基准窗口：语义已定，属性名不可得

**已定（跨实现等价，置信度：高）**：基准窗口就是 **incoming（scaled）候选的 songTime 区间**。决定性证据来自 macOS 25G83 的 C 实现
`And-Mix/stage2/apple-schedule/tempo_relationship.c`：

```c
int am_apple_trailing_loudness_ratio(samples, count, has_vocal_map,
                                     AmAppleTimeRange incoming,      /* <- 候选的 incoming 区间 */
                                     double trailing_duration, double *ratio) {
    region = mean_loudness(samples, count, incoming);          /* 闭区间过滤 */
    if (!(region < 0.0)) return 0;
    trailing = {incoming.end, incoming.end + trailing_duration};
    tail = mean_loudness(samples, count, trailing);
    if (!(tail < 0.0)) return 0;
    *ratio = region / tail;
}
```

调用方 `am_apple_style8_beat_score` 传 `trailing_duration = incoming.end - incoming.start`（与 region 等长）。
这与 iOS 反汇编逐条对应：region=[a,a+b]、trailing=[a+b,a+b+c]、b=c=1（7 个调用点里 5 个传 0,1,1），
ratio=region/tail，两端都必须 <0。⇒ 27.2.1 只是把 26B131 的"绝对秒 start/end"改写成"窗口内的归一化分数 (a,b,c)"，
窗口对象仍是 incoming 候选区间（c 与 b 相同 = 等长尾窗）。

**未拿到**：该窗口属性在 iOS 里的 Swift 名字。两个取法 helper（0x2c0bb4960/0x2c0bb4a40 与 0x2c0bb4bc0/0x2c0b3f8d8）
是协议 witness thunk；调用链上还有 `[0x2da54c818]` 这个 dylddata 槽（cache2 解析出目标 0x18053b920，
落在 libsystem_pthread 的 __TEXT 区间），说明这层访问器还夹着运行时 once/锁，无法仅靠 adrp 反查符号；
而符号表又被 redacted（§12.0）。卡点明确：缺一张"函数地址→Swift 名字"的表。

**对实现的影响：0**——按 incoming 候选区间实现即可。

### 12.2 L2 samplingFrequency：规则已解，数值是逐曲数据

**决定性证据**：`And-Mix/stage2/apple-schedule/build.py` 保存了 macOS 25G83 `loudnessFrequency(sampleCount,duration)`
的原生 17 条指令（`APPLE_LOUDNESS`，镜像 offset 0x19D7C，build.py 会校验字节）。逐条解码（llvm-mc 汇编+objdump 反汇编确认）：

```asm
mov  x8, x0
mov  x0, #0 ; mov w1, #1          ; 默认 .none
cmp  x8, #1 ; b.lt  -> nil        ; count < 1 -> nil
fcmp d0, #0.0 ; b.le -> nil       ; duration <= 0 -> nil
ucvtf d1, x8                      ; d1 = Double(count)
fdiv d0, d1, d0                   ; d0 = count / durationSeconds  -> Hz
frinta d1, d0
fmov d2, #2.0
mov  w1, #0                       ; .some
fcmp d1, d2 ; b.ne -> return d0
mov  x0, #0x4000000000000000      ; 特例：四舍五入后正好 2.0 Hz -> 返回 2.0
ret
```

⇒ **fs = sampleCount / durationSeconds**；若 round(fs) == 2.0 则强制 2.0。
配套的 `am_apple_build_loudness_map`：`period = 1/fs`、`sample_i = (values[i], period*i)`
（时间从 0 起，步长 duration/count，最后样本时间 = duration − period）。

**iOS 侧**：`LoudnessCurve{value: [Float], samplingFrequency}` 是分析 payload 字段——CodingKey 比较代码在
0x2c0ad1c90–0x2c0ad1d98（比较 "value" 与 0x2c0c113e0 的 "samplingFrequency"），二进制里**没有**把 fs 写死的常量。
⇒ 结论：fs 是逐曲数据；实现取 `payload.samplingFrequency`，缺失时按 Apple 的回退规则 `count/duration`（含 2.0 特例）。
这也是第一轮"找不到采样率常量"的根因，不是没找到，而是本来就不存在。

**顺带核对**：__const 常量池读取正确（0.85 @0x2c0bedeb0、0.5/1.0 @0x2c0bebee8 均验证）。
0x2c0bec398 那个槽在缓存里是 0x0000000008020200（既不是合法 double 也不是 float），疑为被 rebase/编码的槽或该处实为表项，
未取到数值 **[推断]**。

### 12.3 L3 Target loudness ceiling / duration delta：两个常量已定

| 项 | 值 | 证据 |
|---|---|---|
| Target loudness ceiling 阈值 | **-30.0 dB**（严格 >） | 0x2c0b7aa34 fmov d0,#-30.0；0x2c0b7aa40–aa54 按 16 字节步长取第 0 个 Double（样本 level）逐个 fcmp，0x2c0b7aa48 fcmp d1,d0; b.gt → 第一个 level > -30 的样本；找不到就由调用方 0x2c0b7a880 打 "Using last sample" |
| outgoing 起点回看窗 | **10.0 s**：[max(end-10,0), end] | 0x2c0b7a640 fmov #-10.0；0x2c0b7a644 fadd；0x2c0b7a64c fmaxnm 与 0；0x2c0b7a674 取样本第二个 Double(songTime) 比较 |
| 最短可截断时长 | **2.0 s** | 0x2c0b7a3d0 fmov #2.0 |
| Minimum significant duration delta | **2.0 s**（第五轮已证实，见 §13.3） | iOS 立即数 double：0x2c0b7a560 `mov x8,#0x4000000000000000` → `stur x8,[x0,#0xe]`；And-Mix C `am_apple_dead_air_regions` 同用 `< 2.0` |
| incoming 起点电平阈值（参考） | **-50.0 dB**（>= -50 才算非静音） | And-Mix C `am_apple_dead_air_regions`；iOS 侧在 0x2c0b7d800–0x2c0b7e900 未搜到 fmov -50，若为 __const 形式则未闭环 |

### 12.4 L4 两个"非常量"调用点：其实是同一族前移变体

- **0x2c0b75918**：d0 来自 lazy 全局 0x2e27cdfe8，其初始化器在 **0x2c0b75560**：

```asm
2c0b75560: adrp x8, 0x2e27cd000
2c0b75564: mov  x9, #-0x4030000000000000    ; 位模式 = 0xBFD0000000000000 = -0.25
2c0b75568: str  x9, [x8, #0xfe8]
2c0b7556c: ret
```

  ⇒ 起点分数 **-0.25**（region 从窗口前 25% 开始）。case 结束。

- **0x2c0b78a2c**：d0 = -0.25 × x27；所在函数 0x2c0b78540 的 prologue 是 `mov x27, x5`（第 6 个整型参数）。
  唯一调用点 0x2c0b783ec：

```asm
2c0b78398: cmp  x8, #0x10 ; b.eq 0x2c0b783c8   ; tag == 16 -> w5 = 2  -> a = -0.5
2c0b783a0: cmp  x8, #0x14 ; b.ne 0x2c0b78414   ; tag == 20 -> w5 = 1  -> a = -0.25
```

  ⇒ (a,b,c) = **(-0.5, 1, 1)** 或 **(-0.25, 1, 1)**，由样式/策略 tag（16 / 20）选择。
  即"把 region 起点前移 25% 或 50%"的两个变体，仍满足 §12.1 的 region+等长尾窗结构。

### 12.5 §11 四项状态

| 项 | 状态 |
|---|---|
| L1 基准窗口属性名 | **语义已定**（incoming 候选区间，跨实现等价证据）；Swift 属性名不可得（符号 redacted + witness/once 链），影响为 0 |
| L2 samplingFrequency 数值 | **规则已解**（fs = count/duration，round==2.0 特例；payload 自带 samplingFrequency）；数值是逐曲数据 |
| L3 ceiling / duration-delta 常量 | **ceiling = -30 dB、回看 10 s、最短 2 s 已证实**；duration-delta 默认 2 s（高置信推断）；incoming 侧 -50 dB（参考） |
| L4 两个非常量调用点 | **完全解决**（-0.25 与 -0.5/-0.25 前移变体，tag 16/20 选择） |


---

## 13. 第五轮（task-19）：loudness 残留两项

### 13.1 incoming 起点 -50 dB 阈值：**iOS 27.2.1 不存在** [证实（否定结论）]

- `__const` 全段扫描：**没有 -50.0 double，也没有 -40.0 / -30.0 double**（-30.0 只以 `fmov d,#-30.0` 立即数出现；全镜像 `__const` 中 0.5 / 1.0 / 2.0 / 10.0 / 0.85 / 0.3 / 0.2 / 0.16 都有，负阈值一个都没有）。
- 全反汇编（365k 行）扫描：`fmov … -50.0` / `#-50` 命中 0 处；`-40.0` 0 处；`-30.0` 3 处（已定位到 0x2c0b41a70 等）。
- iOS 的 incoming region 函数（0x2c0b7e520–0x2c0b7e878，"Incoming loudness region: No samples within first section / before first section" 的所在）只做
  「结构区间取交集（`0x2c0bb4a28/0x2c0bb4b08`）+ `0x2c0b41f9c` 取样本 + `cbz [x+0x10]` 判空」，**没有任何电平阈值比较**；
  它调用的 0x2c0b42790 也只有一次 `fcmp d8,d0`（范围比较）。
- 结论：**-50 dB 只存在于 macOS 25G83 的 `am_apple_dead_air_regions`**（死气检测的 incoming 起点门），iOS 27.2.1 的对应路径没有这个门。
  复现 iOS 时不要加 -50；只有做 dead-air 特性（MAC 参考）才用。

### 13.2 `0x2c0bec398` 不是阈值槽：它是 **os_log 参数缓冲的 4 字节前缀** [证实]

上一轮把 0x2c0b7a54c 的 `ldr d0,[x8,#0x398]` 当成"阈值常量槽"，是被布局骗了。真相：

1. **13 个引用点全是同一种模式**（`dig/ldrref.py` 扫 adrp+ldr）：`ldr d0,[…,#0x398/#0x3a0/#0x3a8]` → `str s0,[x0]` →
   `stur <arg1>,[x0,#4]` → `strh #0x800/#0x802,[x0,#0xc]` → `stur <arg2>,[x0,#0xe]`。
   缓冲区大小 0x16（2 参数）/ 0x20（3 参数）与 `4 + 8 + 2 + [8 + 2]×(n-1)` 完全吻合。
2. **布局用已知常量验证**：average-loudness 日志（0x2c0b41c50，格式 "Average loudness = %f. Maximum insignificant average loudness = %f."）里
   前缀同样来自 __const（0x2c0bec850），而 **arg1 = x23（算出的平均响度）**、**arg2 = `mov x8,#-0x3fc2000000000000` = -30.0 double**（0x2c0b41c40，存在 +0xe）。
   ⇒ 前 4 字节是 **header/prefix**，不是任何参数；真正的阈值是 8 字节 double 立即数，存在 +0xe/+0x18 的参数槽。
3. 该区域字节是低熵表项（`0x08000200`、`0x08020200`、`0x08020300`、`0x08020400` …，随槽位递增 0x100），
   且镜像 **没有 chained fixups / dyld_info**（LC 里只有 EXPORTS_TRIE + SYMTAB；__const 又在 __TEXT 段内），
   缓存字节即运行时字节 ⇒ 它**确实不是 double/float**，也不存在"运行时被 rebase 成阈值"的情况。
   （同族槽：0x2c0bec398 / 3a0 / 3a8 / 850 / 0x2c0bdfc08，都是各日志的 prefix。）

### 13.3 真正的两个阈值：是**立即数**，已证实

| 常量 | 值 | 证据（都在参数缓冲的 arg 槽里） |
|---|---|---|
| **Minimum significant duration delta** | **2.0 s** | 0x2c0b7a560 `mov x8,#0x4000000000000000`（double 2.0）→ 0x2c0b7a564 `stur x8,[x0,#0xe]`；arg1 = d8（Duration delta）在 0x2c0b7a554 `stur d8,[x0,#0x4]`；格式 = 0x2c0c1cec0 "Duration delta = %f. Minimum significant duration delta = %f." |
| **Maximum insignificant outgoing skipped beat count** | **2** | 0x2c0b81b6c `mov w8,#0x2` → 0x2c0b81b70 `str x8,[x26,#0x18]`（第 3 个 %ld）；格式 = 0x2c0c1df90 |

- 第一项与 And-Mix `am_apple_dead_air_regions` 的 `|outgoing_duration - last_sample_time| < 2.0` 完全一致 → **§12.3 的"默认 2.0 s"升格为证实**。
- 第二项与 §6.3 的推断值一致（**2**），升格为证实；同一日志的 arg1 是立即数 1、arg2 是运行时值（`ldr x8,[x19]`），
  由于 arg1 是常量 1，"Maximum bar count / Outgoing skipped beat count" 两个槽的对应关系仍未完全钉死（不影响阈值 2 的结论）。
- 顺带：0x2c0b7a3d0 的 2.0（最短时长）、0x2c0b7a640 的 -10.0（回看）、-30.0（ceiling/均值）都是 `fmov` 立即数 → iOS 的阈值风格就是「立即数 + 参数槽」，不要再去 __const 里找负阈值。

