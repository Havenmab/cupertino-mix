# Apple Music AutoMix —— 算法归属与实测规格

设备根：`/home/ubuntu/ios27.2`（iPhone OS 27.2.1，build 24B156）

## 0. 结论

**算法在 iOS 里，不在 App 里。** 之前说「逐曲分析不在本地」只对 App bundle 成立；系统框架 `MusicUnderstanding.framework` 带着 4 个 Core ML 模型，`MediaPlaybackCore.framework` 带着一个实时神经网络音频单元，缓存里还有 `BeatMatch` / `TimeStretch` / `SongTransition` 的实现。

## 1. 逐曲分析：MusicUnderstanding.framework

路径：`/System/Library/Frameworks/MusicUnderstanding.framework`（18 MB，`LSBundleContainsCoreMLmlmodelc = true`）

| 模型 | 版本 | 输入 | 输出 | 体积 |
|---|---|---|---|---|
| `DownbeatTracker` | 2025.1 | `[1,4096,131]` 帧×频带 | `output_beats` / `output_downbeats` / `output_beats_no_downbeats` `[1,4096]`；`output_tempo` `[1,4096,251]`（251 档 tempo bin）；`output_bpb` `[1,4096,13]`（beats-per-bar 13 类） | 763 K |
| `KeyModel` | 2.2.0 | `[1,661504]` **原始波形**（44.1k ≈ 15 s） | `key_output` `[1,1293,35]`（35 类调性） | 3.0 M |
| `StructuralFeaturesModel` | 3.2.1.dev | `[1,1024,256,1]` mel | `phrases` / `segments` / `sections` / `kind` / `pace` 时间序列 | 8.0 M |
| `InstrumentActivityModel` | 3.2.4cat.dev | `[1,1024,128,1]` mel | `vocals` / `drums` / `bass` / `others` 帧级活动强度 | 6.3 M |

四个模型都带完整 `model.mil`（MIL 图）和 `weights/weight.bin`，结构可直接读。骨干是 conv + gelu/batchnorm（KeyModel 88 个 conv、Downbeat 78 个），部分权重做了 8-bit palettized（`constexprLutToDense`）。`availability.iOS = 17.0` —— 这套能力从 iOS 17 起就在系统里。

**这四样正好凑齐混音决策的全部输入**：节拍网格（beats/downbeats/tempo/bpb）+ 调性（key）+ 段落（phrases/sections）+ 分轨能量（vocals/drums/bass/others）。

## 2. 执行层：MediaPlaybackCore

### 2.1 实时神经网络音频单元

路径：`MediaPlaybackCore.framework/czutbtg4y9/`（随机名目录，`TaskIteration 1106`）

`aufx-nnet-appl.plist`：

```
SampleRate 44100     BlockSize 4096     LookaheadSize 16384   (~372 ms)
Channels in/out 2/2  BatchSize 1        ComputeEngine CPU
NeuralNetImplementationType MIL2BNNS    ModelNetPath vi-nnet.mil
```

`vi-nnet.mil`：`func main(tensor<fp32,[1,2,4096]> audio, …约 50 个 tensor<fp16,[1,448,N]> 状态…)`，N ∈ {2,4,8,…,512}，输出 `target_1`。流式多尺度状态网络，448 通道，15 MB 权重。

`LookaheadSize` 是关键：实时交叉淡化必须提前看到后一段音频，372 ms 正好是过渡预读窗口的量级。

### 2.2 dyld 共享缓存里的符号

缓存位于 `/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld/`（约 5.9 GB，主文件 + .01… 分片）。关键字命中（分片:次数）：

| 关键字 | 命中 |
|---|---|
| `MusicUnderstanding` | .81(linkedit) 124、.26 44、.46 34 |
| `SongTransition` | .32 17、.26 8、.63 4、.19 2 |
| `BeatMatch` | .73 12 |
| `TimeStretch` | .73 6、.81 6、.13 1 |
| `AutoMix` | .19 4、.34 2、.32 2 |

**没有 `elastique`、没有 `zplane`** —— Apple 用自己的时间拉伸实现。

## 3. 用户可配参数

`/System/Library/PreferenceBundles/MusicSettings.bundle`，二进制里留着源文件名 `MusicSongTransitionsSettingsController.swift`：

- 界面：**Song Transitions** → **Transition Style**（`AutoMix` / `Crossfade` / 关）+ **Crossfade Duration** 滑块（`minDuration` / `maxDuration`）
- 存储：`MPPlaybackUserDefaults`，通知 `MPPlaybackUserDefaultsTransitionsEnabledDidChangeNotification`
- API：`areTransitionsEnabledForUserWithCatalogPlaybackCapability:`、`transitionStyleForUserWithCatalogPlaybackCapability:`、`setTransitionStyle:`、`isCrossFadeEnabled`
- 高解析度无损会禁用过渡：`HI_RES_LOSSLESS_TRANSITIONS_WARN`

Apple 自己的功能说明：

> AutoMix：根据对音乐**调性和拍速**的分析，歌曲会在最佳时间节点过渡。
> Crossfade：简单的过渡方式，每首歌按设定时长依次切换。

## 4. 推断的流水线

```
曲目进队列
  └─ MusicUnderstanding：分析出 beats / downbeats / tempo(251) / bpb(13) / key(35) / phrases / sections / 分轨能量
       └─ 决策：section-phrase 边界选切点；按 key 判兼容；按 tempo 决定是否变速；按分轨能量定 bass swap
            └─ MediaPlaybackCore：SongTransition + BeatMatch + TimeStretch + 实时 nnet AU（lookahead 372 ms）
                 └─ 渲染：双流交叉淡化 + 可选时间拉伸 + 神经音效
```

## 5. 对复现的意义

| 环节 | 可复现度 | 说明 |
|---|---|---|
| 节拍/强拍/调性/段落/分轨 | 高 | 输入输出规格已明确，开源同类成熟（beat-this、madmom、BandSplitRNN） |
| 切点决策规则 | 中 | 策略未暴露，但输入齐全，可自行定 |
| 时间拉伸 | 中 | Apple 自研，未用第三方库；Rubber Band / SoundTouch 可替代 |
| 神经音效 | 低 | 只有权重和图，训练目标未知 |

## 6. 与 App bundle 的关系

App（`Music` / `MusicApplication`）里依然 0 个 bpm/tempo/key 符号、0 个 `AVAssetReader`，因为它只是调用方：`autoMixTransitionInformation` 是播放活动上报字段，状态徽标读的是 `SongTransitionsBadge.{crossfading,blending,trimming,mixing}`。分析与执行全部由系统框架完成。
