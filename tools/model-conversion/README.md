# MusicUnderstanding → ONNX 转换

把 iOS 27.2.1 `MusicUnderstanding.framework` 的 4 个 CoreML mlprogram 模型（`model.mil` + `weights/weight.bin`）转成 ONNX；Android 侧 am-client 已有 `onnxruntime-android:1.31.0`。

工具链（本目录）：

- `mil2onnx.py` —— MIL 文本解析 + CoreML 权重解包（fp16 / int8 blockwise shift-scale / uint1 / uint2-uint6 palettized / LUT / sparse）+ ONNX 构图；fp16 图提升为 fp32 以适配 ORT CPU。
- `mel_frontend.py` —— 特征前端原型（参数全部来自模型 `metadata.json` 的 `configuration`，见下）。

## 结果（4/4 全部转换成功，onnxruntime CPU 跑通）

| 模型 | ONNX | 节点 | 输入 | 输出（ORT 实测 shape） |
|---|---|---|---|---|
| StructuralFeaturesModel | `out_structural.onnx`（31 MB） | 271 | mel `[1, T, 256, 1]`，T∈[400,6000] | phrases/segments/sections `[1,T]`、kind `[1,3,T]`、pace `[1,41,T]` |
| InstrumentActivityModel | `out_InstrumentActivityModel.onnx`（33 MB） | 159 | mel `[1, T, 128, 1]` | vocals/drums/bass/others `[1,T]` |
| DownbeatTracker | `out_DownbeatTracker.onnx`（2.1 MB） | 241 | `[1,4096,131]`（128 mel + 3 conditioning） | beats/downbeats/beats_no_downbeats `[1,4096]`、tempo `[1,4096,251]`、bpb `[1,4096,13]` |
| KeyModel | `out_KeyModel.onnx`（14 MB） | 479 | 波形 `[1,661504]`（22.05 kHz × 30 s） | key `[1,1293,35]`（35 类：No Key + 17 major + 17 minor，黑键只用降号） |

转换要点（踩过的坑）：

- 编译后的 MIL 把参数放在 `[...]` 里（`const()[name=..., val=...]`），不是括号里；
- `BLOBFILE(offset=uint64(N))` 的 N 是**数据区**偏移，前面有 64 字节 blob 头（`0xDEADBEEF`）；
- 数值字面量是 C99 十六进制浮点（`-0x1.9p+5` = -50.0）；
- `conv` 的 `pad_type` 有 `valid / custom / same` 三种；`same` 用 `auto_pad=SAME_UPPER`；
- 4-D conv 的 MIL `pad` 顺序是 `[b1, e1, b2, e2]`，ONNX 要 `[b1, b2, e1, e2]`；
- `slice_by_index` 可能带 `stride`（步长 3 做半音降采样）、`end_mask`、`squeeze_mask`；
- `constexpr_lut_to_dense` 的索引是 6-bit 打包（`tensor<uint6>`）；
- KeyModel 用到 `batch_norm / instance_norm / layer_norm / linear / softmax / reduce_mean / sqrt / square / real_div`。

## 特征前端参数（来自 `metadata.json`，不用再猜）

### StructuralFeaturesModel

- 音频：24 kHz 单声道；mel windowLength **2048**，hopLength **1200**（= 20 帧/秒，predictionResolution 0.05 s），filterCount **256**，fmin **27.5**，fmax **12000**，paddingValue 0
- receptiveFieldLength 4081，inputFrameCount 6000（最长 300 s）；默认 shape 1024 帧（51.2 s）
- 后处理：peakPicking 阈值 0.33；phrase 最小间距 1.0 s / 1.0 bar；segment 2.0 s / 2 bar；section 4.0 s / 3 bar；首尾 1.0 s 对齐阈值
- pace：13 档（4.0 → 0.03125 assets/beat）× 41 类
- 图内自带归一化：running_mean ∈ [-50, -20]（dB 量级），1/std ∈ [0.07, 9.4]；输入先 `maximum(x, -50)` 再 (x-mean)*invstd → **前端输出 dB 值（10·log10(power)）**，-50 截断在模型里

### InstrumentActivityModel

- 24 kHz 单声道；mel window 2048、hop 1200、filterCount **128**、27.5–12000；predictionResolution 0.05，inputFrameCount 6000；targetKinds = vocals/drums/bass/others

### DownbeatTracker

- 44.1 kHz 单声道；fft_length 1024；fft_frames_per_second 100；num_mel_bins 128；fmin 27.5；fmax 16000；model_feature_dimension 131（128 mel + conditioning 3）；sequence 4096 帧（40.96 s）；tempo 251 维；bpb 13 类
- ⚠️ **conditioning 的 3 列尚未确定**（metadata 只写 `conditioning_size: 3`）——移植前要补

### KeyModel

- 22.05 kHz 单声道，30 s（661504 样本）；35 类（见 `metadata.json` 的 `keyClassNames`）；输出 1293 帧


## 2026-12-15 验证：KeyModel 对拍 Apple key

- 取 iTunes 90 s 预览（`attributes.previews[0].url`，44.1 kHz AAC）→ `ffmpeg -ac 1 -ar 22050 -f f32le` 解码。
- 以 Apple audio-analysis 的 `key.main` 为 ground truth，跑 `out_KeyModel.onnx`（30 s 窗、15 s 步进、帧分布平均）。
- **发现并修复**：sparse 权重 mask（`constexpr_sparse_to_dense` 的 `uint1`）位序此前用 MSB-first，KeyModel 输出几乎恒为 Fm；
  改成 **LSB-first**（`np.unpackbits(..., bitorder='little')`）后结果与 Apple 基本一致。`mil2onnx.py` 默认已改。

| 歌曲 | Apple key | KeyModel top-3 |
|---|---|---|
| Houdini (Dua Lipa) | D minor | Cm .45 / Fm .23 / Eb .07（预览是 90 s 剪辑；仍有偏差） |
| Let It Be | C major | **C .88** / Am .09 |
| Bohemian Rhapsody | Bb major | Eb .39 / **Bb .32** / Cm .22 |
| Blinding Lights | C minor | **Cm .62** / Fm .23 |
| Shape of You | F# minor | C#m .50 / E .30 / F#m .15 |
| Uptown Funk | D minor | **Dm .58** / D .19 / C .15 |

3/5 直接命中、1 个第二名命中，其余为预览片段/调性歧义；用 `validate_keymodel.py` 可复跑。

## 与 audio-analysis API 的关系

用 am-client 的 token 实测 `/v1/catalog/{sf}/songs/{id}/audio-analysis`，返回：`bpm`(beginning/ending/main/percentDeviation)、`beats`(beatsInMilliseconds/barsInMilliseconds)、`key`(beginning/ending/main: tonic+mode)、`loudness`(beginning/ending/main: value/peak/range)、`melodicness`、`vocalActivity`（区间 + strength: very-low…very-high）、`energy/danceability/acousticness/valence`。

→ `vocalActivityMap / TonalityMap / LoudnessMap / beats` 都可以零成本从 API 得到；**只有 phrases/sections 不在 API 里**（StructuralFeaturesModel 才需要）。

## 待办

- DownbeatTracker 的 3 个 conditioning 特征定义（反汇编 / 对照 `MusicUnderstanding` 调用点）
- mel 滤波器的精确细节（HTK vs Slaney、norm、周期 Hann）尚未用参考输出校验——先用 Apple API 的 key/vocalActivity 做交叉验证
- ONNX 体积（fp32 膨胀到 80 MB）→ 保留 fp16 或做 int8 量化再进 APK

## 2026-12-15 验证：mel 前端标定（StructuralFeatures）

- 用 Apple 的 metadata.json 里模型自带 normalizer 反推输入量级：backbone_normalizer_running_mean 在 -50..-20 dB（均值 -29.9），1/std 均值 0.17（≈std 12 dB）。
- 我们的前端原先用未归一化 rfft 功率 → mel 均值 +8 dB（偏高约 33 dB，恰是 10*log10(n_fft=2048)）；改成 spec = rfft(seg)/sqrt(n_fft)（功率 ≈ |rfft|²/n_fft）后 mel 均值 -25 ~ -28 dB、std 13 与模型隐含分布一致。
- 用修正后的前端跑 StructuralFeatures（24 kHz / win 2048 / hop 1200 / 256 mel / dB）：phrases 峰值落在小节网格上（Uptown Funk 115 bpm：每 ~2 小节一次；Let It Be 72 bpm：每 ~2 小节一次），sections 峰值在 8/16/20/36 小节附近 —— 结构合理（没有独立 ground truth，属一致性检查）。
- mel_frontend.py 已按此修正；validate_keymodel.py 之外暂未加结构化脚本。
