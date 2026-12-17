# macOS 27.2.1（26B131）引擎对照（2026-12-16/17 补充）

本仓库主研究目标是 **iOS 27.2.1（24B156）**。这一页是同一代 macOS 27.2.1（**26B131**）`_SonicKit_MusicKit` 的函数级补充：
它补上了 iOS 侧没有落地的几块（调度层、自动化参数表、DSPGraph 默认值、remix reverb 真身、图驱动位置）。
**地址/偏移是 26B131 的**，与 iOS 24B156 不通用；跨平台结论请按「规则/常量」使用，按「地址」核对时以各自镜像为准。

## 1. 定位与工具（可复用）

- 镜像：macOS 27.2.1 rootfs（`/home/ubuntu/macos27.2.1`）+ dyld shared cache。
- `_SonicKit_MusicKit`：image base **0x2b5db7000**；`__text` 0x2b5db8c38..0x2b5f1ef1c；`__const` 0x2b5f1f0a0；`__cstring` 0x2b5f52e40；`__oslogstring` 0x2b5f5aa90；`__AUTH_CONST` 0x2dcccd4d8；`__DATA` 0x2e222dbc0。
- linkedit：`dyld_shared_cache_arm64e.81.dyldlinkedit` 中 `linkedit_offset = vm − 0x2e656c000 + 0x4000`；
  `_SonicKit_MusicKit` 的 LC_SYMTAB = symoff 0x28e05380 / nsyms 5343 / stroff 0x2a885070（本地符号多为 type_layout/symbolic/调试，**不是**函数）；
  LC_DYLD_EXPORTS_TRIE = dataoff 0x1722be10 / size 0x19cc8（**4354** 个导出，地址是 image 相对偏移 → VA = base + addr）；
  LC_FUNCTION_STARTS = dataoff 0xf0993e8 / size 0x3a00（**12619** 个函数起点，首个 0x2b5db8c38）。
- Swift 静态字符串：小串内联（末字节 0xE0|len），大串 word0=count|0xD0、word1=(cstring 地址−0x20)|0x8000…（getter 里 `sub #0x20` → 实际字节 = 低 48 位 + 0x20）；JSON 键/校验文案在 `__cstring`，**不被 ADRP+ADD 直接引用**（走静态 String 对象 / 内联小串），按地址扫描引用会漏。
- 工具/脚本见 `tools/macos27/`（dyld 映射规则、exports trie 解析、函数起点/调用图扫描、`AutomationEffectParameter` 表解码、`aep_table.txt`）；`README` 在 `tools/macos27/README.md`。

## 2. 调度层（`TransitionPlanner`）与时钟

- `Transition.Schedule` = enum `continuous` / `stepped`。
- `TransitionPlanner.Configuration{transitionSchedulingPolicy}` 默认 = **`continuous`**；`TransitionSchedulingPolicy` = enum `{ stepped(stepDuration: Double), continuous }`。
  macOS 默认 getter 返回 (payload 0.0, tag 1)：tag 1 无 payload（`__derived_enum_equals` 在 tag 1 时跳过 payload 比较）→ continuous。
- `SteppedSchedule.defaultStepDuration = 0.2 s`、`validStepDurationRange = (0.0001, 1.0)`；`StepTransitionTimeCalculator{preferredTransitionTimes, preferredStepDuration}`。
- 分发函数 **0x2b5ef70fc**（`TransitionPlanner.transition` 在 0x2b5efa974 调用）：
  - `w2 == 1`（continuous）→ `0x2b5e7d5ac` 构建 376 字节的 song/continuous schedule；
  - 否则（stepped，payload double = stepDuration，先校验 0.0001..1.0）→ **0x2b5e7eb7c**（And-Mix 记作 `DefaultSteppedTransitionScheduler`）→ 同样调 `0x2b5e7d5ac` → `0x2b5f1326c(prev, stepDuration)` 转成 stepped / `PlaybackTime` schedule。
  - 两条路径共用一个「style → song schedule」构建器 `0x2b5e7d5ac`（`MappedAutomationValue` 解析、ramp 组装都在这里/其下层）。
- 三种时钟：`PlaybackTime{songTime, stretchedSongTime, transitionTime}`；`SteppedSchedule` 的 `AutomationPoint.time` / `AutomationRamp.timeRange` 是 `PlaybackTime`；
  `SongSchedule.songTime(at:)` / `playbackRate(at:)` 存在于 continuous 侧，同时给出 song/transition/playback 两套 range；
  `TransitionTimeMap{outgoingTransitionTimeRange, incomingTransitionTimeRange, midpointTransitionTime}`；`PlaybackAlignmentSchedule{timeMap, timeCalculator}`。
- `MappedAutomationTime{defaultTime}`：JSON `{"default": {relative, offsetInSeconds}}` 包装；`MappedAutomationValue` 见 §4。
  JSON 键（`__cstring`）：`placement{start,end,relative,offsetInSeconds,default}`、`parameterName`、`parameterId`、`startTime/endTime/startValue/endValue/interpolation`、`outgoing/incoming/offset/duration/instructions`。
  校验文案：`Parameter ID invalid.` / `Start value invalid.` / `End value invalid.` / `Curve ID invalid.` / `Normalized time invalid.` / `Automation ramps not in chronological order. Parameter =` / `Too many playback rate ramps.` / `Invalid playback rate ramp curve. Required playback rate ramp curve =` / `ID and/or default value missing.` / `Duplicate parameter in automation schedules. Parameter =`（校验函数例：0x2b5ed5eec，引用 `MappedAutomationTime`/`MappedAutomationValue` 类型元数据）。
- **仍未解出**：`AutomationTime{normalizedTime, timeOffset}` / `relative` / `offsetInSeconds` → 歌曲秒的数值解析公式（尤其零长度 placement，style 15/16 的 `fx_mixer_wet` placement {0,0}/{0.5,0.5} 是否塌缩为阶跃）只定位到校验函数与 JSON 键，**没有解析函数结论**，不要当成已证。

## 3. DSPGraph 与 `AutomationEffectParameter`

- `DSPGraph.dspg` 读全：AUX 分支 `AUReverb (aufx rvb2 appl)` = AUReverb2；remix reverb 在 `AURemixFX`（`aufx remx appl`）内部。
- 默认值（27.2.1 图文件，`__TEXT`/`__const` 解码见 `tools/macos27/`）：
  `Ga1g/Ga2g/Ga3g=1, Ga4g=0`；`RXxt=120`；filter A/B `RXae/RXbe=0, RXaf/RXbf=1000, RXar/RXbr=0, RXat/RXbt=0`；
  repeater `RXpe=0/RXpr=1/RXpm=1`；reverb `RXve=0/RXvt=1/RXvs=0/RXvd=1/RXvw=1`；delay `RXde=0/RXdr=10/RXdf=0/RXdg=0`；
  gater `RXge=0/RXgr=1/RXgd=1/RXgw=0.5/RXgg=0.5/RXgf=0.5`；flanger `RXfe=0/RXfr=1/RXfm=1/RXff=0/RXfd=0/RXfc=0`；
  tape stop `RXte=0/RXtr=4`；phaser `RXse=0/RXsr=1/RXsf=0/RXsm=0.5`；`RXls=0`；
  `Fcf1=2500/Fcg1=0/Fbw1=2`；`HP1/HP2=10/22000, HP1r/HP2r=0`；`DLdw=0/DLdt=1/DLfb=50/DLlf=2500`；
  `RVdw=0/RVga=1/RVmi=0.008/RVma=0.05/RVlf=1/RVhf=0.5/RVrr=1`。
- **`AutomationEffectParameter` 全表 69 项**（styleParameterID → 效果参数 id，`valueRange`，`defaultValue`）已解出：
  `tools/macos27/aep_table.txt`（列：`styleParameterID -> id [lo,hi] default`）。关键项：
  `fx_mixer_dry→Ga3g [0,1] 1`、`fx_mixer_wet→Ga4g [0,1] 0`、`send_mixer_gain→Ga2g 1`、`player_gain→Ga1g 1`、`out_gain→out_gain [0,1] 0`、`ts_rate→ts_rate [0.03125,32] 1`、`bypa→bypa 1`；
  `hp_cutoff_freq→HP1f [10,22050] 10`、`lp_cutoff_freq→LP1f [10,21829.5] 22000`、`lp_reso→LP1r [-20,40.01] 0`；
  `fx_delay_*→DLdw/DLdt/DLfb/DLlf`；`fx_reverb_*→RVdw [0,100]/RVga [-20,20.01]/RVmi [0.0001,1]/RVma [0.0001,1]/RVlf [0.001,20]/RVhf [0.001,20]/RVrr [1,1000]`；
  `remixfx_*→RX*`（`RXvt [1,200]` 秒、`RXde/RXdr [0,23]`、`RXge/RXgr [0,15]`、`RXpe/RXpr [0,7]`、`RXfe/RXfr [0,15]`、`RXat/RXbt [0,2]`…）。24 个样式的全部取值都在值域内。
- 用途（客户端修的两个问题）：① 缺失的 remix 参数回落改用 27.2.1 图默认值（例：style 19 开 repeater 但没写 `remixfx_repeater_mix`，图默认 1，旧回落 0 → repeater 静音）；② AUX_REVERB 分支按表补齐 `RVhf/RVmi/RVma/RVrr/RVga` 并逐项对齐值域（客户端实现见 `am-client`，不随本仓库提交）。

## 4. 样式标量：`MappedAutomationValue`（纠偏）

- `MappedAutomationValue{defaultValueForID: Double, id, defaultValue: Double}` 是**标量值规格**：`{"parameterName": "bpm"|"beat_length"|"dynamic_beat_length"}` 或 `{"default": N}`；
  未知 ID 时打 oslog `Mapped automation value missing. ID = %s.`。
- 解析发生在调度/规划阶段（`TransitionPlanner.transition` → … → `DefaultSteppedTransitionScheduler` → style→schedule builder），**没有**按 rate 缩放的值映射；24 个样式的标量只有 bpm / beat_length / dynamic_beat_length（另 remixfx_beats_per_minute 等是普通数值参数）。
- 规则：`regionBpm = round(120·beatCount/regionSpan)·0.5`（本 lane 区域拍网格，20..300 外回落全曲 bpm）；`beat_length = 60/bpm`；
  `dynamic_beat_length = 60/(bpm>120 ? bpm·0.5 : bpm)`（>120 BPM 半速拍，Hiphop Delay 用）。
  实现：`kotlin/.../integration/StyleScalars.kt`（含测试）。
  客户端旧实现用全曲 `bpm.main`（Apple analysis，1468058171 = 84.4）且从未传 dynamic 值 → style 15 在 >120 BPM 曲上 delay 减半、style 10/16 的 beat_length 偏 0.7%。

## 5. Remix 混响真身：`CLiveRemixerFX_FreezeReverb` → `CPlatinumVerb`（纠正）

`SonicAudioUnits.framework`（image base **0x2ad60e000**，subcache `.67`）里是整套 LiveRemixer 效果实现（`CLiveRemixerFX_AutoFilter / BitCrusher / CombiFilter / Flanger / FreezeReverb / Gater / Phaser / Repeater / Reverse / Scratcher / TapeDelay / TapeStop`）。
**remix reverb 不是 AUReverb2**：`CLiveRemixerFX_FreezeReverb`（ctor 0x2ad624b18，setter 0x2ad625664/680/6ec/71c，FXProcess 0x2ad625810）包装 `CPlatinumVerb`（ctor 0x2ad646f6c，`Coefficients` 0x2ad6479e4，`Core` 0x2ad6481d4 / 0x2ad648784）。

结构（高置信）：
- 5 tap 早期反射（18 ms 窗口、predelay 1 sample；表 0x2e1aa53ec / 0x2e1aa54c8）；
- 单声道 fed 晚尾：**7 路并行反馈梳状**（延迟 `int(Fs·T[i]/86)`，T={1.0,1.45,1.2193,1.711,1.8521,1.3531,1.109} → 48 kHz 下 558/809/680/955/1033/755/619 样本）+ **每声道 4 级全通**（g=0.7，T2={0.001,0.00585,0.0197,0.0093}）；
- 2 个 `CBiquadChain`（tone 5000 Hz / 400 Hz band 0 dB）+ 输出 250 Hz 级；无 prime/seed/Hadamard/双衰减。

参数语义（AU 参数表 0x2d8e6fcf8；`MapAddress` 0x2ad659450；`CLiveRemixer::Coefficients` 0x2ad61f3fc）：
- `RXvt`（AU id 11）**秒，1..200，默认 1**；衰减为**单一标量** `g_i = min(1, exp10(−3·delay_i/(Fs·time·0.99)))`（toneA=99）→ **RT60 = 0.99·RXvt，没有 0.7 倍高频衰减**；
- `RXvs`=send（线性 0..1，50 ms 平滑，送入 reverb）；`RXvd`=dry（reverb 之后相加）；`RXvw`=post/wet（`[960] = 0.36·RXvw`，最终 wet = `RXvw·(0.54·ER + 0.036·Late)`）；`RXve`=on/off（100 ms send ramp、10 ms 输出淡出）；
- `RXdr` TapeDelay 速率表 24 项 = {1, 4/3, 3/2, 2, …, 192}（我们 `TAPE_DELAY_DIVISORS` 一致）；`RXdf`=feedback（线性 0..1 → 0.7·fb）、`RXdg`=mix（×100）；
- Filter A/B：cutoff 归一化 `t = (1/3)·log10(clamp(fc,20,20000)/20)`；type 0/1 选两个状态变量滤波（LP/HP），type 2 自动：`t ≥ 0.5`（≈632 Hz）选高段，并 remap `2t` / `2t−1`；共振只进平滑 CSource → `CStateVarTV` 调制（Q-vs-resonance 曲线未解）。

对既有实现的含义：
- AUX 分支（`aufx rvb2 appl`）= AUReverb2，按 `RV*` 表调参（`RVlf/RVhf` 双衰减、`RVmi/RVma/RVrr`），**保持**；
- remix 混响用 AUReverb2 是结构不忠实的近似；客户端当前折中：单标量 `T60 = 0.99·RXmt`（`lowDecay = highDecay = 0.99·RXvt`，去掉 0.7 阻尼）、`RXvt` 1..200、send/dry/wet 顺序不变；**完整 CPlatinumVerb 实现未做**。
  若要 1:1：按上面结构移植（ER/7 comb/4 allpass/tone 滤波器），本页给的是高置信骨架 + 若干中置信细节（ER 精确公式、250 Hz 级类型）。

## 6. 图驱动：AVFoundation `AVAudioMixProcessingEffect`，伸缩在哪一侧

- SmartTransitions 图**不是** AUGraph/AVAudioEngine：`_SonicKit_MusicKit` 导入 `AVAudioMixProcessingEffect` / `AVAudioMixProcessingEffectParameter` / `AVAudioMixProcessingEffectScheduledParameterEvent` / `AVAudioMixInputParameters` / `AVMutableAudioMix` 等；
  `SmartTransitionData` 带 `outgoingSongAudioMix: AVAudioMix?` / `incomingSongAudioMix`；producer 入口 `NESC.loadTransitionData`（0x2b5e5b950）；
  graph text 来自 bundle 资源 `DSPGraph.dspg`（loader 0x2b5efddf4，graphIdentifier `smartTransitionsGraph` @0x2b5f58a10）；
  实现落在 AVFCore/AVFoundation（`AVAudioMixProcessingEffect`），不是 SonicAudioUnits。
- **dspg 里没有 time-stretch/ts_rate 节点**；`ts_rate` 由 `Transition` 模型的 `TimeStretchingSchedule` / `PlaybackTime` 以及 `SmartTransitionSongData.speedRampMappings: [CMTimeMapping]?` 实现（player/composition 时间映射）。
- **未证明**：AVFCore 里 mix processing effect 与 time-pitch 阶段的先后（未反汇编完）。**最佳推断（中置信）**：AVAudioMix 阶段工作在 player item/presentation 时间线上 → 图在伸缩**之后**，时间常数是输出/转场秒；若成立，delay time、reverb decay/time、min/max delay、LFO/gater/flanger/repeater/phaser/tape-stop 周期需要按当前 rate 缩放（song 域常量 = 输出域常量 × rate），gain/cutoff/dry-wet/feedback/enable 无关。**不要把这条当已证结论**。

## 7. 仍缺 / 未证

| 项 | 状态 |
|---|---|
| `AutomationTime`/placement 解析公式、零长度 placement 语义 | 只定位校验函数/JSON 键，公式未解 |
| AVFCore 图与 time-pitch 顺序 | 未证（推断：图在后） |
| remix reverb ER 精确公式、250 Hz 级类型、Q-vs-resonance | 中置信 / 未解 |
| `stepDuration` 实际由调用方传什么（默认 0.2 s vs 客户端 0.5 s 网格） | 未证；`Configuration.default=continuous`，stepped 仅在调用方给 stepped 时用 |
| macOS 26B131 与 iOS 24B156 规则差异 | 需逐项对照；本页规则在 iOS 侧是否一致未逐条验证 |
