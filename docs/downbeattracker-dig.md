# DownbeatTracker 的 3 个 conditioning 通道：挖掘报告

> 对象：`/home/ubuntu/ios27.2/System/Library/Frameworks/MusicUnderstanding.framework/DownbeatTracker.mlmodelc`
> （input `[1,4096,131]` = 128 mel + 3 conditioning；输出 beats/downbeats/beats_no_downbeats `[1,4096]`、tempo `[1,4096,251]`、bpb `[1,4096,13]`）
> 结论先行：**conditioning 不是可从 Swift 接口/模型元数据里读出的外部 hint，而是 PreProcessor 内部按帧拼进 131 行特征里的 3 行附加信号；实际跑模型时 3 列置 0 就能工作（Uptown Funk 上 beats 与 Apple audio-analysis 对齐覆盖率 0.76 / 精确率 0.86），但“3 列的精确公式”本轮没有从二进制里恢复出来。**
> 证据强度：结构/接口部分（中高）；零列可用 + 前端/归一化（高，有对拍数字）；3 列公式（**未定**，给候选假设与强度）。

---

## 1. TL;DR

1. **模型结构（MIL 确认）**：131 行被当成一张 `1×131×4096` 的单通道“频谱图”，**128 mel + 3 conditioning 都是同一维（H=131）的行**，没有单独分支：
   `input[1,4096,131] → transpose[1,131,4096] → expand_dims[1,1,131,4096] → ConvNeXt 栈`，
   频率轴 H：`131 →(maxpool) 65 → 32 → 16 → reshape(64×16=1024, H=1) → 1×1 conv heads`。
   3 个 conditioning 行和 mel 行一样被 7×7 卷积 + 池化混进全局特征；**模型里没有任何 normalization/softmax 层**。
2. **Swift 侧（MusicUnderstanding 二进制 / Swift reflection 元数据确认）**：
   - `PreProcessor` 类只有 4 个存储属性：`numMelBins: Int`、`numConditioning: Int`、`minValue: Float`、`maxValue: Float`（无 hint、无 tempo、无外部状态）。
   - `BeatTracker`（struct，9 字段）：`configuration, model, audioProvider, fftProcessor, melFilterBank, preProcessor, inputCollector, outputCollector, postProcessor` —— **没有任何字段能装外部 conditioning/hint**。
   - `beatTrackerHints: [Hint]` 只在 **`PostProcessor`** 里（还有 `DownbeatHMM` / `hintPenalty` / `timeSignaturesToConsider`）；`HintType = {beat, tempo, timeSignature}`（恰好 3 种）。
   - `ModelInputCollector`：`overlapFeatures, numMelBins, modelInputLength, melSpectrum: [Float]`；`ModelOutputCollector` 存 beat/downbeat/tempo/bpb 与 overlap 参数。
   - DownbeatTracker 的 `Configuration`（12 字段，带 CodingKeys）：`sampleRate, bufferSize, zeroPadding, fftLength, fftFramesPerSecond, numMelBins, melFilterMinFreq, melFilterMaxFreq, numConditioning, overlapFeatures, overlapPostprocessing, windowSizePostprocessing`。
3. **实验（ONNX + 自写 44.1k 前端）**：
   - **输入必须归一化**：直接把 dB 塞给模型 → tempo/bpb logits 到 `-1e8` 量级、bpb 均值 -7e8（完全垃圾）；`zscore`/`ln` 同样垃圾。`clip(dB, lo..0) → (x-lo)/(0-lo)` 才正常（lo=-50~-60）。
   - **bpb**：UF/Shape of You/Let It Be/合成 4/4 → argmax 全部 = **4**（4/4），所以 bpb 类索引就是 beats-per-bar（0 可能是 “无/未知” 类，垃圾输入时常胜出）。
   - **tempo**：argmax 索引 ≈ BPM（±1~2）：Uptown Funk 114→115、Shape of You 96（Apple 主 bpm 192 的 half-time）→95–97、Let It Be 69–73→146（=2×73，倍速错误）；**索引 0 疑似特殊 “unknown” 类**（干净输入里是次优，垃圾输入里常胜出）。251 类的精确 BPM 表未定。
   - **与 Apple audio-analysis 对拍**（preview 30 s，对齐偏移搜索 20 ms 步长、±55 ms 容差）：
     | 歌（preview） | 归一化 | coverage | precision | 对齐 shift | 备注 |
     |---|---|---|---|---|---|
     | Uptown Funk 114 BPM | clip(-50,0) | **0.759** (44/58) | **0.863** | 0.22 s | 51 峰；tempo mode 115(0.59)、bpb 4(0.83) |
     | Uptown Funk | clip(-60,0) | 0.517 (30/58) | 0.750 | 0.22 s | 40 峰；tempo mode 115(0.42) |
     | Shape of You（Apple 192 = 2×96） | clip(-50,0) | 0.406 (39/96) | **0.951** | 0.14 s | 41 峰，只有 Apple 一半拍（half-time）；tempo mode 95(0.48) |
     | Let It Be（69–73） | clip(-60,0) | 0.694 (25/36) | 0.658 | 43.3 s | 38 峰在 136 BPM（2×）；tempo mode 146(0.33) |
     | Let It Be | clip(-50,0) | 0.167 | 0.667 | — | 安静段被 -50 截掉太多，只出 9 峰 |
   - **conditioning 消融（Uptown Funk，clip(-60,0)）**：
     | cond 取值 | tempo mode | bpb | beats 峰 | 对齐 matched/peaks | 结论 |
     |---|---|---|---|---|---|
     | 全 0 | 115 (0.42) | 4 (0.79) | 40 | 30/40（cov 0.52） | 正常 |
     | 全 1 | 115 (0.46) | 4 (0.79) | 39 | 28/39 | 与全 0 几乎一样 |
     | 线性 ramp 0→1 | 115 (0.45) | 4 (0.80) | 40 | 30/40 | 与全 0 几乎一样 |
     | 全 -1 | 24 (0.20)，top=[188,120,194,…] | 5 (0.22) | 2 | 1/2 | **崩** |
     | 标准正态随机 | 222 (0.13) | 0 (0.39) | 129 | 31/129（prec 0.24） | **崩** |
   - **“hint” 猜测编码消融（Uptown Funk）**：
     | cond 构造 | 结果 |
     |---|---|
     | ch0 = 114 BPM 的 0/1 拍脉冲（其余 0） | **崩**：tempo mode 231，peaks 83，matched 19/58 |
     | ch0 = 150 BPM 脉冲 | 崩：tempo mode 0，peaks 151，matched 30/58 |
     | ch1=114/250、ch2=4/12（常数） | 与全 0 相同（tempo 115、bpb 4）→ 常数 hint **不被读取** |
     | ch1=150/250、ch2=3/12（错的 hint） | 仍 tempo 115、bpb 4 → 同上 |
     | 脉冲114 + 常数 hint | 结果又回到全 0 水平（tempo 115、bpb 4） |
     → 至少可以否定“ch0=拍提示脉冲、ch1=tempo 标量、ch2=bpb 标量”这种最朴素的 hint 编码。

---

## 2. 静态检查：模型里 conditioning 怎么被消费

`model.mil`（fp16 图，输入 fp32 cast 后）：

```
input_to_fp16  = cast(input)                    # [1,4096,131] fp16
x_3_cast_fp16  = transpose(perm=[0,2,1])        # [1,131,4096]
input_1_cast_fp16 = expand_dims(axis=1)         # [1,1,131,4096]
res_1_cast_fp16   = conv(weight[8,1,1,1])(input_1)             # 1x1: 1→8
input_3_cast_fp16 = conv(weight[1,1,7,7], pad=3)(input_1)      # 7x7: 1→1
input_5_cast_fp16 = conv(weight[32,1,1,1])(input_3)            # 1x1: 1→32
input_7           = gelu(input_5)
x_5_cast_fp16     = conv(weight[8,32,1,1])(input_7)            # 1x1: 32→8
input_9           = add(x_5, res_1)                            # → [1,8,131,4096]
...  ConvNeXt 栈：H 131 → pool 65 → 32 → 16 → reshape 1024
```

- **没有“128 列走 A、3 列走 B”的分支**：第一层 1×1 卷积的输入通道数 = 1、卷积核在 (H,W) 上滑动——131 个原始特征维被当作空间 H；conditioning 就是 H 上的 3 行。
- 特征维 H 的演化：`131 → 65 → 32 → 16`，最后 `reshape` 把 `64ch × 16` 拼成 1024 维（H=1），再接 1×1 conv 输出头：3 个 1→1（beats/downbeats/beats_no_downbeats）+ 1→251（tempo）+ 1→13（bpb）。
- 操作直方图（metadata.json）：`sigmoid×3, reshape×6, cast×6, conv×78, add×23, transpose×6, gelu×23, lut×78, maxpool×3, expand×1`——**没有归一化（mean/std）、没有 softmax**。所以：
  - 输入归一化必须由外部（PreProcessor）完成；
  - 三个 activations 头是 sigmoid（0..1 概率）；tempo/bpb 头是**线性 logits**（argmax 即可，不需要 softmax）。
- 权重尺度（从 `weights/weight.bin` + LUT 复算）：
  - 首层 1×1 resample weight = `[0.449, 0.255, -0.198, -0.216, -0.750, -0.042, 0.877, 0.428]`，bias ±0.6；
  - 首个 7×7 conv `[1,1,7,7]`：absmean **1.41**、max 21.5；block 1×1 `[32,1,1,1]` absmean 1.51；后续 block 权重 absmean 0.17–0.41；
  - 若输入是原始 dB（均值约 -26），首层输出量级会到几十，不符合后面的小权重/GELU；**输入应是归一化到约 [0,1] 的小量**（与实验一致）。

## 3. Swift 侧证据（MusicUnderstanding 二进制）

二进制来源：rootfs 的 dyld shared cache（`.../com.apple.dyld/dyld_shared_cache_arm64e.46` = __TEXT；Swift 类/结构元数据在 `.54.dylddata`，`__AUTH_CONST` 在 `.54`；直接 `carve_text.py` 出来的 `cache-text/MusicUnderstanding` 只有 __TEXT）。Swift 字段布局由 `__swift5_types/__swift5_fieldmd/__swift5_reflstr` 解析（脚本/结果：`model-conversion/downbeat_swift_layouts.txt`）。

- `PreProcessor`（class）元数据记录（.54.dylddata 0x2750e1bd0，descriptor 0x24eb724ac），字段偏移 16/24/32/36：
  `numMelBins: Int, numConditioning: Int, minValue: Float, maxValue: Float`。
- `BeatTracker`（struct，metadata 0x26dc172c8；descriptor 0x24eb72e48）字段偏移 `[0, 0x58, 0x60, 0x68, 0x70, 0x88, 0x90, 0x98, 0xa0]`：
  `configuration, model, audioProvider, fftProcessor, melFilterBank, preProcessor, inputCollector, outputCollector, postProcessor`（9 个）。

  | 字段 | 类型线索 | 结论 |
  |---|---|---|
  | `configuration` | 结构体（0x58 字节） | `Configuration`（12 字段，见下） |
  | `model` | DownbeatTracker（CoreML wrapper） | 生成的 model class |
  | `preProcessor` | PreProcessor 类 | 唯一做“模型输入”的地方 |

- `Configuration`（struct，descriptor 0x24eb731f0，fieldmd 明确 12 字段）：`sampleRate: Double, bufferSize: Int, zeroPadding: Int, fftLength: Int, fftFramesPerSecond: Double, numMelBins: Int, melFilterMinFreq: Float, melFilterMaxFreq: Float, numConditioning: Int, overlapFeatures: Int, overlapPostprocessing: Int, windowSizePostprocessing: Int`。
  - DownbeatTracker.mlmodelc 的 metadata.json 只有 `params.*`（sample_rate/fft_length/.../conditioning_size=3），**没有 `configuration` JSON**，也没有 overlap* 的数值；框架里也没有 Resources/JSON（framework 目录只有 .mlmodelc + Info.plist，CodeResources 无 Resources 项；rootfs 全文搜 `overlapFeatures` 无文件命中）。→ 这些值来自代码内默认值/由 params 合成，尚未恢复出具体数字（unknown）。
- `ModelInputCollector`（class，0x2750e1cd0）：`overlapFeatures, numMelBins, modelInputLength, melSpectrum: [Float]`（偏移 16/24/32/40）。
- `ModelOutputCollector`（class）：`overlapFeatures, overlapPostprocessing, windowSizePostprocessing, beatActivations, beatNoDownbeatActivations, downbeatActivations, tempo: [Int], beatsPerBar: [Int], offsetFeatures, offsetPostprocessing`。
- `PostProcessor`（class，descriptor 0x24eb730cc）：`predictions, configuration, beatTrackerHints: [Hint], maxAllowedTempo, numProcessedBlocks, computeVariableTempo, computeConstantTempo, beatsConstantTempo, beatsVariableTempo, summedConstantTempoConfidence, summedVariableTempoConfidence`。
  - `PostProcessorConfiguration`：`framesPerSecond, tempoDimension, bpbDimension, forceVariableTempo, forceConstantTempo`。
  - 另有 `PulseTrain`（class）：`length, framesPerSecond, tempo, lag, pulseTrain: [Float], spikes, baseValue` —— 后处理用 tempo 构造脉冲串（不是模型输入）。
- Hint / HMM 体系（全部在 **后处理**）：
  - `HintType = {beat, tempo, timeSignature}`；`Hint`：`type, time, frame, weight, bpm, allowedDeviation, isDownbeat, timeSignature`。
  - `DownbeatHMMConfiguration`：`timeSignaturesToConsider, states, transitions, timeSignatureToEncoding, encodingToTimeSignature`；`DownbeatHMMState {type,isDownbeat,timeSignature}`；`DownbeatHMMTransition {from,to,density}`；`DownbeatHMM {configuration, hintPenalty: Float}`。
  - `DownbeatHMMConstructor` / `MetroDownbeatHMMState`（`index,isDownbeat,isDownbeatPredecessor,type,encodedTimeSignature,timeSignature,transitions`）—— 一个带时间签名状态机的 downbeat HMM，`hintPenalty` 是对 hint 的惩罚项。
  - oslog：`Confidence Constant Analysis / Running Constant Analysis / Running Windowed Constant Analysis / Confidence Variable Analysis / Average Variable Tempo Confidence / Choosing Variable Tempo / Choosing Constant Tempo` → 后处理同时算 constant / variable tempo 两套 beats 再按累计置信度选。
- 输出 key：`__cstring` 有 `output_downbeats`(0x24eb85180)、`output_beats_no_downbeats`(0x24eb85160)；`output_tempo`/`output_bpb`/`output_beats` 在代码里内联构造（0x24ea869c8 / 0x24ea86a84 / 0x24ea867ac；wrapper 的 `DownbeatTracker.prediction` 在 0x24ea867e4 附近）。这说明输出名就是模型 metadata 里的那 5 个。

## 4. 3 个 conditioning 是什么：候选假设与证据强度

### H1（**中**）：PreProcessor 从 melSpectrum 派生的 3 个逐帧辅助信号（或其中部分为常数），不是外部 hint
- 支持：`PreProcessor` 只有 `numMelBins/numConditioning/minValue/maxValue`；`BeatTracker` 无 hints 字段；`ModelInputCollector` 只存 `melSpectrum`；`beatTrackerHints` 在 PostProcessor。
- 支持：全 0 conditioning 时模型完全可用（UF beats 对 Apple 0.76 覆盖 / 0.86 精确），全 1 / ramp 与全 0 几乎一致（常数/缓变信号基本不被依赖）。
- 支持：`minValue/maxValue` 与输入归一化强相关（见 §5：dB 需要 clamp+affine 才工作）。
- 不足：具体公式（是 3 个 mel 统计量？频谱通量/能量？还是纯常数 padding？）**未恢复**。

### H2（**低–中**）：与 `HintType` 的 3 类（beat/tempo/timeSignature）对应，是 hint 的模型内编码
- 支持：`HintType` 正好 3 个 case；`Hint` 含 `frame, weight, bpm, allowedDeviation, isDownbeat, timeSignature`，适合逐帧条件化；`conditioning_size=3`。
- 反对：hint 只在 PostProcessor（HMM + hintPenalty）；BeatTracker/PreProcessor 拿不到 hints；实测把 tempo/bpb 常数写进 ch1/ch2 完全不影响输出；ch0 的 0/1 拍脉冲反而把输出搞崩；只有“脉冲+常数 hint”一起又恢复正常，说明网络对这些列的响应不是朴素 hint 语义。
- 若 H2 成立，编码也不是朴素标量/脉冲（可能是平滑先验、Gaussian over allowedDeviation、或以 hint 生成的 pulse train 归一化进 [0,1] 等）；**无直接证据，暂不采信**。

### H3（**低**）：窗口有效性/位置类通道
- 支持：存在 `overlapFeatures/overlapPostprocessing/windowSizePostprocessing`、`offsetFeatures/offsetPostprocessing`，会做 4096 帧窗口重叠/补零；`fftFramesPerSecond=100` 与 30 s preview 补零到 4096 帧（40.96 s）确实存在边界。
- 反对：全 0 的 cond 在 30 s 有效段内照样工作；若 0 表示 invalid 且模型依赖它，边界外应明显抑制，未观察到。
- 结论：不排除（例如 3 列是 valid mask / 窗口内位置 / 与
overlapFeatures
相关），但优先级低于 H1。

### H4（**低**）：上一轮/上一步的 tempo/bpb/脉冲反馈
- 支持：PostProcessor 里确有 `PulseTrain`（tempo, lag, pulseTrain, spikes, baseValue）与 constant/variable tempo 两套分析；`beatTrackerHints` 可带 bpm。
- 反对：BeatTracker 没有轮次状态字段；常数 ch1/ch2 无效；脉冲 ch0 直接崩溃；`DownbeatHMM` 只用后处理 activations。
- 结论：低。

### 综合判断
- **预测**：3 列是模型输入的一等公民（与 mel 同行），**很可能是与 mel 同源的辅助特征或归一化后的 hint/位置信号**；训练时很可能以一定概率置零（dropout），因此推理时**可以安全置 0**。
- 绝不能填大负数/随机噪声（会崩）；填常数 0/0.5/1 安全；脉冲/未知语义别乱填。

## 5. 前端 / 归一化（实验标定）

自写前端（`model-conversion/downbeat_probe.py`）：44.1 kHz 单声道；周期 Hann 1024；hop 441（100 fps）；center=reflect pad 512；`power = |rfft(x·w)|² / 1024`（与 structural 模型一致的口径）；128 个 HTK 三角 mel（fmin 27.5、fmax 16000、floor((n_fft+1)·hz/sr)）；`dB = 10·log10(max(mel, 1e-10))`。

- 实测 mel 分布：Uptown Funk mean −26.3 dB / p5 −50.3 / p95 −6.0；Let It Be mean −36.2 / p5 −62.8 / p95 −7.4。
- 归一化扫描（同一 mel，仅换 norm；UF）：
  - `db`（原始）：bpb logits 均值 ~−7e8，tempo top 乱 → 不可用；
  - `zscore` / `ln`：同样垃圾；
  - `clip[−50,0]→[0,1]`：最好（coverage 0.759 / precision 0.863；tempo 115, 0.59；bpb 4, 0.83）；
  - `clip[−60,0]`、`−70`：依此变差；`clip[−100,0]`、`affine`（不 clamp）：差。
- 但安静歌（Let It Be）在 [−50,0] 下过截断（只 9 个峰），[−60,0] 更好。说明：**clamp 下限大约在 −60…−50 dB**；且我们的 mel 绝对电平/滤波细节与 Apple 未必完全一致（可能差几 dB）。
  - 候选：`minValue=-50, maxValue=0` 或 `minValue=-60, maxValue=0`，`x'=(clamp(dB,min,max)-min)/(max-min)`。structural 模型的图内 normalizer 恰好在 −50 dB 截断（README），**-50 有旁证**；但本轮无法从二进制拿到 `PreProcessor.minValue/maxValue` 的常量（`__const` 里没找到 −50/−60 的 float，可能由配置/代码合成；`Configuration` 里也没有 min/max 字段）。
- 行序：mel 在 0..127、cond 在 128..130（feature_dim=131=128+3 的自然拼法）→ 结果正常；反过来 cond 在前（3+128）也能跑但稍差（coverage 0.431 vs 0.517）。**推定 mel 在前、conditioning 在后**（中置信）。
- 30 s preview 用 0 补到 4096 帧（40.96 s）可行，前 30 s 输出正常。

## 6. 输出语义 / 后处理

- `output_beats / output_downbeats / output_beats_no_downbeats`：sigmoid 概率；实测峰值稀疏（mean≈0.01、p99≈0.4，个别饱和到 1.0）。用 threshold≈0.3、min_distance≈5 帧做 peak picking 可得到 ~48–51 个峰/30 s（UF 114 BPM ≈ 52 个拍），多数落在 Apple beats 上（precision 0.86–0.95）。
- `output_tempo [251]`：线性 logits；逐帧 argmax 后取众数。观测：
  - Uptown Funk 114 → **115**；Shape of You 96 → **95–97**；Let It Be 73 → **146**（=2×73）。
  - 结论：**argmax 索引 ≈ BPM 值（±1–2）**，不是 `BPM−30`；有常见半/倍速歧义；索引 0 疑为“无/未知”特殊类（干净输入时是次优、垃圾输入时常胜出）。251 类精确表（0 是否特殊、范围 1..250 还是 30..280）**未定**：需要合成 click/更多歌标定（本轮 cal3 的合成鼓点太 OOD：bpb 仍稳 4，但 tempo 众数常落 0/28，beat 间距离散，不能用来拟合表）。
- `output_bpb [13]`：线性 logits；UF/SOY/LIB/合成曲 argmax 全 = **4**（4/4），confidence 0.65–0.87；类索引即 beats-per-bar（0 疑为未知类；1..12 对应 1..12 拍/小节，需更多 3/4、6/8 样本验证）。
- 后处理（未反汇编实现，仅结构）：`PostProcessor` 做 peak picking + constant/variable tempo 两套 beat 候选 + `DownbeatHMM`（时间签名状态机 + hintPenalty）；`RhythmResult` 输出 `beats, bars, beatsPerMinute`。若要接 Kotlin，HMM 部分（`timeSignaturesToConsider, states, transitions, density, hintPenalty` 的数值）仍是黑盒——本轮未挖。

## 7. 仍未知

1. **conditioning 3 列的精确定义**（本轮最大未知）。PreProcessor 的方法体未反汇编出来（Swift 类 vtable/方法未定位；二进制是 arm64e + PAC，符号被剥离；`PreProcessor` 的 class metadata 记录里只有字段偏移与少量 code 指针，未定位到特征构造函数）。
2. `PreProcessor.minValue/maxValue` 的具体常量与归一化公式（候选 -50/0 或 -60/0、clamp 后线性到 [0,1]）。
3. Apple 的 mel 实现细节：窗口（Hann vs sqrt-Hann）、是否 center/reflect、FFT 归一化、HTK vs Slaney、dB 下限/eps——我们前端与 Apple 的偏差未知（从对拍 precision 0.86–0.95 看大致接近）。
4. tempo 251 类的精确 BPM 表与 0 类语义；bpb 13 类完整定义（1..12? 0=?）。
5. `Configuration` 的 `overlapFeatures / overlapPostprocessing / windowSizePostprocessing` 默认值，以及输入窗口 overlap 的具体拼接方式（40.96 s 窗、100 fps 下 overlap 多少帧）。
6. `DownbeatHMM` 的 `timeSignaturesToConsider / states / transitions / hintPenalty` 数值与 `PostProcessor` 的 peak picking 阈值；`beatTrackerHints` 的对外 API 入口（`MusicUnderstandingSession` 配置里能否传 hint）。
7. 真实设备上的 CoreML fp16 执行 vs 我们 fp32 ONNX 的数值差异（预期影响小）。

## 8. 接入建议（Kotlin/Android）

**是否值得接**：
- 对 AutoMix：**收益有限**。Apple 服务端 `audio-analysis` 已给 beats/bars/bpm；本地 DownbeatTracker 只能“离线/无网兜底”或用于细粒度本地 downbeat。且 conditioning 未定、后处理 HMM 未挖、还有半/倍速风险 → **不建议本轮接**，继续用服务端网格（现状）。若必须本地：可用 `output_beats` + `output_downbeats` 的 peak picking 粗网格，或仅用 tempo/bpb 做自洽性校验。
- 若将来接，最小可用路径（按本报告）：
  1. **前端**：44.1 kHz 单声道；1024 周期 Hann / hop 441×2？不——hop 441（100 fps）；center reflect；`power=|rfft|²/1024`；128 HTK mel（27.5–16000）；`dB=10log10(max(mel,1e-10))`；`x=(clip(dB, lo, 0)-lo)/(0-lo)`，**lo 先取 −50，再用真机/更多歌标定**（−60 对安静歌更稳）。
  2. **拼输入**：[1,4096,131]，前 128 列 mel，后 3 列 **0**（或常数 0.5）；不足 4096 帧 0 补齐；长曲按 4096 帧窗口+overlap 滑窗（overlap 数值待补，先用 0 或 50% 并在边界取中间段）。
  3. **推理**：ONNX `out_DownbeatTracker.onnx`（fp32 提升版，2.1 MB 文件；ORT CPU 实测 1–2 s/40.96 s 窗，Kotlin/Android ORT 可用；当前未量化）。
  4. **输出**：beats/downbeats/beats_no_downbeats 做 peak picking（阈 0.3、最小间隔 5 帧；再用局部极大 + 与 tempo 网格一致性）；tempo 取逐帧 argmax 众数（注意半/倍速：与邻段/历史做倍率消歧）；bpb 取众数（4=4/4）。
  5. **不要**：把 beat pulse 或 tempo/bpb hint 直接塞 conditioning（实测会崩/无效）；用未归一化 dB。
  6. **验证**：与 iTunes preview + Apple audio-analysis 的 beats 做 ±55 ms 对拍（脚本已写好），要求 precision >0.8、coverage >0.6（含拍/半拍口径）。
- 与现有关系：Apple 服务端 beats/bars（grid-align 已经在用）> BeatNet 32 s 兜底 > 本地 DownbeatTracker（备选）。

## 9. 复现

```bash
# 依赖：numpy+onnxruntime 在 /tmp/pylibs（PYTHONPATH=/tmp/pylibs）；44.1k f32le 音频
# 1) 单文件：mel + 归一化 + 模型 + 输出摘要
PYTHONPATH=/tmp/pylibs python3 model-conversion/downbeat_probe.py \
  --audio /tmp/dbeat/pv_943946671.f32 --norm norm01 --clip=-50,0 --cond zero \
  --order mel_cond --out-prefix /tmp/dbeat/uf
# 2) 归一化扫描（UF 与 Let It Be；需要 /tmp/dbeat/mel_*.npy）
PYTHONPATH=/tmp/pylibs python3 /tmp/dbeat/cal2.py
# 3) 合成 click/鼓点（tempo/bpb 语义标定）
PYTHONPATH=/tmp/pylibs python3 /tmp/dbeat/cal3.py
# 4) 条件/归一化/顺序消融 + 与 Apple beats 对齐（UF/SOY/LIB）
PYTHONPATH=/tmp/pylibs python3 model-conversion/downbeat_ablation.py
# 5) hint 编码消融（脉冲/常数 tempo/bpb）
PYTHONPATH=/tmp/pylibs python3 model-conversion/downbeat_hint_ablation.py
```

说明：
- `model-conversion/downbeat_probe.py` 是自包含前端 + 推理 + 摘要脚本（`--norm db|db_clip|norm01|zscore|ln`、`--clip lo,hi`、`--cond zero|one|negone|rand|ramp`、`--order mel_cond|cond_mel`、`--center/--htk`）。
- `downbeat_ablation.py` / `downbeat_hint_ablation.py` 依赖 `/tmp/dbeat` 里的 mel 缓存与 `/tmp/aa_*.json`（Apple audio-analysis），只作实验记录；若要重跑先在 `/tmp/dbeat` 放好音频/preview。
- Swift 侧：`model-conversion/downbeat_swift_layouts.txt`（从 `__swift5_fieldmd/__swift5_reflstr` 解析出的关键类型字段）；原始二进制在 `cache-images`/`cache-text`（`cache-text/MusicUnderstanding` 只有 __TEXT；Swift 元数据在 dyld cache `.54.dylddata`；本轮临时脚本在 `/tmp/dbeat/`：`swiftmeta.py`(Mach-O 段映射),`sw3.py`(类型/字段解析),`cacheread.py`(子缓存 VM→文件映射),`mu.asm`(反汇编)）。
- 关键地址：PreProcessor descriptor `0x24eb724ac`（元数据记录 0x2750e1bd0）；Configuration `0x24eb731f0`；BeatTracker `0x24eb72e48`；PostProcessor `0x24eb730cc`；DownbeatHMM `0x24eb73160`；模型 wrapper prediction `0x24ea867e4`；输出 key 串 `0x24eb85160/0x24eb85180`。

## 10. 实验备注（负面结果/坑）

- 直接 dB / zscore / ln：tempo/bpb logits 爆炸（bpb 均值 ~−7e8、−3e7；tempo top 随机），不要用。
- conditioning 全 -1 或随机：崩；全 1 / ramp：无害（与全 0 几乎同）。
- 合成纯 click/鼓点（cal3）：bpb 稳定 4，但 tempo 众数落在 0/28 且 beat 间距很散——**合成信号 OOD，不能用于 tempo 映射标定**；要用真实曲目 + Apple audio-analysis（本轮只用了 3 首：UF/SOY/LIB，preview 30 s）。
- “pulse 在 ch0 + 常数 hint 在 ch1/ch2”又恢复正常的现象，说明模型对 3 列的联合分布敏感；在公式未知前，**只用全 0/常数**。
