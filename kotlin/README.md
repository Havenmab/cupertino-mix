# automix-kotlin — iOS 27.2.1 AutoMix 决策链 Kotlin 骨架

纯 Kotlin/JVM 实现，包名 dev.amautomix.automix。目标是把
automix-impl.md / automix-spec.md / automix-recipe.md 里已经逆向确认的
决策链落成可编译、可测试的骨架，Android 与桌面 JVM 共用。

不包含 Android API、不包含音频 IO、不包含 287 KB 的 TransitionStyles.json
（该文件仍从 iOS / And-Mix 资源流式加载，不入库）。

## 快速使用

~~~kotlin
// 1. 载入 24 条样式（文件路径由宿主提供，测试用合成 fixture）
val catalog = FileInputStream("/path/TransitionStyles.json").use { StyleCatalog.load(it) }

// 2. 构造两首歌的结构（字段名对齐 TransitionInfo；tempoSegments 为扩展）
val outgoing = TransitionInfo(
    downbeats = listOf(Downbeat(0.0, 0, true), Downbeat(2.0, 1), Downbeat(4.0, 2)),
    phrases = listOf(Phrase(0.0, 120.0, 0)),
    sections = listOf(Section(0.0, 60.0, 0), Section(60.0, 120.0, 1)),
    averageTempo = 120.0,
    beatsPerBar = 4,
    expectedStereoDuration = 120.0,
    tempoSegments = listOf(TempoSegment(0.0, 120.0, 120.0))
)
val incoming = outgoing

// 3. 计划一次过渡
val planner = AutoMixPlanner(catalog)
val plan = planner.plan(
    PlannerInput(
        outgoing = outgoing,
        incoming = incoming,
        outgoingGenres = setOf(17),
        incomingGenres = setOf(17),
        tonalityTag = 1,
        leadingVocals = false
    )
)

// 4. 0.2 s 调度网格
val anchors = listOf(0.0, 0.5)
val grid = StepSchedule.boundaries(anchors)   // [0.0, 0.2, 0.5]

// 5. 展开选中的样式并生成纯数据渲染计划
val style = catalog.byId(plan!!.styleId)!!
val program = PureDataRenderer().render(
    RenderRequest(
        style = style,
        outgoingRegion = TimeRegion(plan.outgoing.startSec, plan.outgoing.endSec),
        incomingRegion = TimeRegion(plan.incoming.startSec, plan.incoming.endSec),
        outgoingBpm = plan.outgoingBpm,
        incomingBpm = plan.incomingBpm,
        transitionSeconds = 10.0
    )
)
val events = program.events()          // 双 lane 参数自动化事件
val mix = program.dualLaneMix          // 双 lane 增益包络
~~~

## 目录结构

| 路径 | 内容 |
|---|---|
| model/Models.kt | Beat / Downbeat / Phrase / Section / TempoSegment / StableRange |
| model/TransitionInfo.kt | TransitionInfo 及其 downbeat / phrase / section / duration 视图 |
| model/TempoMap.kt | 按 tempo segment 重叠加权求候选区间 BPM，回退 averageTempo / 120 |
| catalog/Curve.kt | 7 条插值曲线（数学照抄 And-Mix TahoeStyleCatalog27） |
| catalog/StyleModel.kt | RelativeTime / Placement / ScalarSpec / Automation / Instruction / StyleDef |
| catalog/Dto.kt | kotlinx.serialization DTO，兼容 placement 多出的 incoming 键与 null offset/duration |
| catalog/StyleCatalog.kt | parse(String) / load(InputStream) / byId / all / EMPTY |
| planner/StrategyFamily.kt | 四族流派门控；52 允许 / 89 禁止集合逐字照抄 TahoePlanner27 |
| planner/Candidate.kt | Candidate / PlannedTransition / WeightedCandidate |
| planner/RecipeBars.kt | 样式 duration 优先，缺失时回退 {5:2, 15/16/18/20:4, 13/14:10, 12/17:16, default:8} |
| planner/PlannerConfig.kt | 候选上限 16 小节、速率 {0.5,1,2}、匹配阈值、SongTimingBounds |
| planner/Gates.kt | TempoCompatibility / TonalityGate / LoudnessProvider / StabilityFilter |
| planner/Scorer.kt | 四族打分、Style 17/19 特例、调性硬淘汰 |
| planner/Selector.kt | DJB2 + 配对种子 + 毫点加权轮盘 |
| planner/AutoMixPlanner.kt | 候选生成、四族门控、约束、打分、每样式择优、全局选择 |
| scheduler/StepSchedule.kt | 0.2 s 步进边界（0.0→0.5 得 0.0,0.2,0.5） |
| scheduler/LaneExpander.kt | placement 解析 + 曲线求值 + 每 lane 参数时间序列 |
| render/Renderer.kt | Renderer 接口、LaneProgram、DualLaneMixPoint、DSP 参数常量 |
| render/PureDataRenderer.kt | 纯数据实现：双 lane 混音包络 + ts_rate/滤波/delay/reverb 参数泵 |

## 已实现（对应 automix-impl.md 的 Stage 0–5）

- Stage 0：下行/上行候选按 downbeat 枚举；网格按族选择
  firstPhraseStartDownbeat 或 lastSection；上限 16 小节。
- Stage 1：四族流派门控；Filtered 的 52/89 集合；两端同为 Pop 时把
  Filtered 让给 Pop。
- Stage 2：recipeBars 优先读 catalog duration；速率 mult ∈ {0.5,1,2}；
  tempo 闸门 tight 0.16 / expanded 0.287；HipHop/Pop 用
  matchedBars/outBars >= 0.75，其余用 matchedBars >= min(bars,4)；
  SongTimingBounds 的位置约束；StabilityFilter 注入点。
- Stage 3（第五轮按 dig-scoring.md 重写为 factor 模型；第七轮再修）：
  score = base × ∏factors + 0.001×overlap（仅当 >0）；base 按策略族：
  BM 8/12=20、9=50；Hiphop 15/18=100；Pop 16/20=50；Dance 17=75、19=17；
  其余 style 不走本评分路径（base 0）。
  因子：8=[tempo,vocals,barRatio,loudness]、12=[tempo,1,vocals,loudness]、
  9=[tempo,eligibility,matchedBars>7,notCrossing,vocals,loudness]（6 因子）、
  17=[tempo,tonality,vocals,loudness]、19=[tempo,1,vocals,1]；
  barRatio 公式已给：barFactor(beats, targetBars=8, relationship∈{0:0.5,1:1,2:2}) = (beats*k/4)/targetBars。
- Stage 4：DJB2(5381, h*33+b)、pairSelectorSeed(outMs+inMs)、按 score
  降序、毫点 total、unsigned(seed) mod total、依次减。
- Stage 5：placement 解析、7 条曲线、ScalarSpec(bpm/beat_length/
  dynamic_beat_length，20–300 有效窗口)、StepSchedule、lane 展开。
- 纯数据 Renderer：双 lane 的 out_gain/player_gain、ts_rate、lp/hp 滤波、
  send mixer、fx_mixer_wet/dry、delay/reverb 参数全部生成事件序列。

## 未实现 / 明确不在本骨架内

- CandidateGenerationStrategy 的另外两类：DeadAirRemoval、
  FallbackCrossFade；以及 TransitionComplexity / criteria 上限。
- StylingStrategy 的降级链：timing accuracy、订阅内容、空间音频 edit list、
  metadataMismatchCrossfade、timeStretchedCrossFadeWithEffects。
- 播放器状态机（ITEM TRANSITION SETUP/START/PIVOT/END）、cold-start
  margin、adjustabilityMargin、additionalSetupBuffer、backward seek 重算。
- 真实 DSP：AURemixFX / Rubber Band / biquad / Freeverb 的音频处理；
  Renderer 只产出参数事件，不产出 PCM。
- TransitionTimeMap 的逐 downbeat PCHIP 映射；Render 用归一化线性映射替代。
- native 层的 trailingLoudnessRatio、tonalityTag 编码、pairTempoRelationship
  具体实现（见下一节注入点）。
- maximumTransitionDuration / maximumBarCount 等 criteria 默认值（spec
  里仍是中低置信推断）。

## 4 个未决项：可注入接口与默认假设

1. TempoCompatibility（planner/Gates.kt）—— **已定论**（dig-tempo.md）
   默认 NaturalLogTempoCompatibility：dist = |ln(outBpm) − ln(inBpm × mult)|，
   mult ∈ {0.5, 1, 2}；compatible ⇔ dist ≤ 0.16（紧）/ 0.287（扩展）。
   布尔值为“松弛”，另提供 relationshipTag()：0xFC=不兼容，否则 0x80|k（需拉伸）
   或精确相等时裸 k。e.g. 107→131：ln=0.2024（扩展通过、紧不通过），
   若按 log2=0.2920 会被误拒。
2. TonalityGate（planner/Gates.kt）—— **已闭环**（dig-tonality.md）
   默认 REQUIRE_POSITIVE：tonalityTag > 0 视为兼容。**参考实现已补**
   （model/Tonality.kt + TonalityTest）：
   - **门槛样式 = {9, 17}**（dig-scoring.md §8.2）：style 9 为乘性因子 0/1（F2 调性兼容），
     style 17 为提前 return 0；style 8/12 无调性约束。
     Scorer(tonalityGatedStyles = ...) 可配置。
   - Tonality = (tonic 12 值, mode major/minor/neutral)；TonalityMap 是分段调性图
     {start?, main, end?}，不是兼容矩阵
   - 判定用五度圈两张 12 项表（从 __AUTH_CONST 字节级导出）：
     identical < similar(关系大小调) < compatible(同调式相邻) < incompatible；
     同主音大小调判 incompatible
   - tonalityTag 编码：字段 tonic|(mode<<8)，0x0300 = absent；>0 兼容 / 0 缺失 / <0 不兼容
3. LoudnessProvider（planner/Gates.kt）
   默认 NONE 返回 null，scorer 按 And-Mix combineScore 的 NaN 分支取 1.0。
   **参考实现已补**（model/LoudnessModel.kt，依据 dig-loudness.md）：
   - trailingLoudnessRatio = mean(region) / mean(trailing)，两个均值都必须 < 0
   - 均值 = 闭区间内 dB 值的算术平均；显著阈值 -30 dB、淡出速率阈值 1.0 dB/s
   - 窗口映射 region=[a,a+b] / trailing=[a+b,a+b+c]（默认 0,1,1）
   - vocal 显著 = strength >= 3 且 != 5；leadingVocals = 存在显著区间且 start <= 参考时刻
   - 第六轮补充：vocalCrossing(lead, follow) 实现逐拍人声重叠（跳过哨兵 5，max of min != 0/5）；
     缺 structure/vocalMap 时视为 crossing（factor 0）
   - 第三轮补充：samplingFrequency() = count/duration（rint==2.0 强制 2.0）；
     outgoingStartSample() 用 -30 dB ceiling + 10 s 回看 + 2 s 最短窗口；
     窗口变体 WINDOW_LEAD_25 / WINDOW_LEAD_50 = (-0.25,1,1) / (-0.5,1,1)
4. StabilityFilter（planner/Gates.kt）
   默认 ALLOW_ALL。**第四轮已补参考实现**（model/StabilityModel.kt，依据 dig-stability.md）：
   - BeatStabilityMap{regions} / BeatStabilityMapRegion{startEvent,endEvent,timeSignature,averageTempo}
   - requireBeatStability 已对到策略（dig-stability.md §8）：Dance(17,19)/Filtered(8,9,12)/SoftSkip = true，
     HipHop(15,18)/Pop(16,20) = false；SmartCrossFade/DeadAir/Fallback 不走该检查
   - minimum compatible matching bar count = 8；reduced-to-minimum floor = 8；
     maximum insignificant outgoing skipped beat count = 2（已证实：立即数 2 + cmp x27,#2; b.gt）；
     minimum significant duration delta = 2.0 s（立即数 0x4000000000000000，已证实）
   - 候选必须落在 stable bar range（scaled 与 shifted 两套都查）；缺失即弃

## 默认假设与规格歧义（显式标注）

已证实（来自 And-Mix Java / iOS JSON，可直接核对）：

- 曲线 7 条公式、placement 解析式、ScalarSpec 的 BPM 20–300 窗口。
- 52 个 FILTERED_ALLOWED / 89 个 FILTERED_DENIED 集合。
- 四族 styleIds：Dance [17,19]、Filtered [8,9,12]、HipHop [15,18]、
  Pop [16,20]；Filtered 的“两端不能同为 Pop”实现。
- 打分公式与 Style 17/19 特例；Style 9/17 的 tonality 门槛。
- DJB2 与毫点轮盘；StepSchedule 的 0.2 s 边界规则。
- catalog duration 优先，回退表 {5:2, 15/16/18/20:4, 13/14:10, 12/17:16,
  default:8}。
- SongTimingBounds 的 minimumOutgoingStart：D>=60 时 max(0,D-30)×0.5；
  D<60 时 min(D,2.0)。

推断 / 简化（需真机或完整反编译确认）：

- 候选窗口生成为“每个 downbeat 结束、长度固定 recipeBars（上限 16；
  开头不足 recipeBars 时缩短）”，锚点只约束结束 downbeat，不约束起点；
  不是 AM 的 prepareBeatPairFromStructure 全量组合，因此不会产生
  “16 小节硬塞进 5 小节”的全部中间形态。
- matchedBars 定义为 min(outBars, round(inBars × mult))。AM 的
  matchedBarCount 在 native，具体配对规则未见。
- 网格锚点缺失时回退到 0：没有 sectionBoundary 时用最后一个 section 起点，
  再不行用 0；没有 phrase 时用 0。AM 在无边界时返回空候选。
- Tempo 闸门用乘法缩放后的 incoming BPM；Style 12 在 AM 中是
  “tight 不通过且 expanded 通过”，本实现只要求 expanded 通过（更宽松）。
- SongTimingBounds 的 minimumOutgoingEnd 对称取 minimumOutgoingStart；
  maximumIncomingEnd 取歌长。只有 minimumOutgoingStart 有直接证据。
- 速率 mult 是枚举 {0.5,1,2}，未实现 AM 的 windowRelationship 推导。
- Style 8/9/12 的 recipeBars 来自 JSON duration=8；若 catalog 缺失，
  回退 default=8，而不是显式写 8。样式 19 同理（JSON duration=8）。
- 选择排序同分时保持 family/styleId 的插入顺序（AM 只做 score 降序，
  Java stream 稳定；本实现显式固定顺序以保证确定性）。
- Renderer 的 lane 时间映射是“区域归一化线性”，不是原生逐 downbeat
  时间图；只影响事件时间戳，不影响参数值。
- incomingMinBars 16/16/9/9（AM 独有，与 JSON duration 冲突）按
  automix-impl.md 的建议弃用，改由 recipeBars 驱动。
- endOffsetInMilliseconds 已接进模型但未参与约束；AM 的 Java 侧也未见
  使用点。
- TransitionInfo 额外保留 tempoSegments 字段；iOS 元数据未暴露该字段，
  但没有它无法为候选区间取 BPM。

## 测试覆盖（JUnit 5）

| 测试 | 覆盖点 |
|---|---|
| catalog/CurveTest | 7 条曲线在 0/0.5/1 的点值、clamp、名称解析 |
| catalog/ScalarSpecTest | bpm 窗口、beat_length=60/bpm、dynamic_beat_length、默认值 |
| catalog/StyleCatalogTest | 顶层数组、duration、offset null、placement 多 incoming 键、time/scalar box、InputStream |
| planner/SelectorTest | DJB2 已知向量、pair seed、0/边界 draw、同分稳定、过滤非正/NaN |
| planner/RecipeBarsTest | catalog duration 优先、回退表、未知样式 default 8 |
| planner/GatesTest | tight/expanded tempo、Filtered 52/89 与 Pop 排斥、tonality、默认注入、SongTimingBounds |
| planner/ScorerTest | base 100/50/20、vocals 0.75、Style 17/19 特例、负乘积 |
| planner/PlannerTest | Dance 出样式、位置下界 35 s、tonality 淘汰 17、空流派、HipHop lastSection 锚点、Pop 双端、注入闸门、注入响度、确定性、无 downbeat |
| scheduler/StepScheduleTest | 0.0→0.5 得 0.0,0.2,0.5；0→1 全网格；非法输入；终点保留 |
| scheduler/LaneExpanderTest | placement 公式、ramp 时间/值、分段求值、track 采样、ts_rate 查找 |
| render/PureDataRendererTest | 双 lane、ts_rate 端点、双 lane 包络、区域偏移映射、滤波/reverb 分类 |

## Gradle 依赖片段

~~~kotlin
plugins {
    kotlin("jvm") version "2.0.21"
    kotlin("plugin.serialization") version "2.0.21"
}

dependencies {
    implementation("org.jetbrains.kotlinx:kotlinx-serialization-json:1.7.3")

    testImplementation(platform("org.junit:junit-bom:5.11.3"))
    testImplementation("org.junit.jupiter:junit-jupiter")
    testRuntimeOnly("org.junit.platform:junit-platform-launcher")
}

tasks.test { useJUnitPlatform() }
~~~

本仓库自带完整的 settings.gradle.kts / build.gradle.kts。本机没有
kotlinc / Gradle，但交付时已用 Gradle 缓存中的 Kotlin 2.5.0 编译器
（含 kotlinx-serialization 插件）离线编译 main 与 test，并用
JUnit Platform 1.11.3 跑通 63 个测试（0 失败）。
（收尾后由 lead 集成 dig-tempo 结论：TempoCompatibility 换为
 NaturalLogTempoCompatibility，并在 GatesTest 增加
 naturalLogMetricMatchesIosBehaviour 一条，共 64 条；该次改动未在有
 Kotlin 编译器的环境重跑，Gradle 离线缺插件标记无法复现构建。）

有 Gradle 的环境直接：

~~~bash
cd automix-kotlin
gradle test
~~~

## 证据来源与边界

- 数据与 DSP：iOS 27.2.1 的
  /System/Library/PrivateFrameworks/_SonicKit_MusicKit.framework/TransitionStyles.json
  与 DSPGraph.dspg；JSON 24 条、sha256 与 And-Mix 的
  transition_styles_27.json 一致。
- 决策逻辑：And-Mix stage2/android/src/TahoePlanner27.java、
  TahoeStyleCatalog27.java、TahoeStepSchedule.java。
- 交叉说明：automix-impl.md / automix-spec.md / automix-recipe.md。
- 本目录只放代码与测试；不复制样式 JSON，不依赖 Android，不修改
  /home/ubuntu/ios27.2。


## 2026-12-17 同步（决策链 27.2.1 细则 + 参考 DSP/分析/集成）

- 决策链：`planner/AutoMixPlanner.kt`、`planner/FallbackStyle.kt`、`planner/Gates.kt`、`planner/PlannerConfig.kt`、`planner/Scorer.kt`、`model/LoudnessModel.kt`、`scheduler/RateSchedule.kt`（native 候选网格/trim/shift、A1 fallback/dead-air、rate 步进表；测试 120 项）。细节见 `docs/planner-27.2.1-rules.md`。
- 参考 DSP（`dsp/`）：`AppleAutomationRamp`（自动化曲线 tag 0/64/128…）、`AutoMixReverb2`（AUReverb2 近似；remix 真身是 CPlatinumVerb，勿当最终解）、`AutoMixSmartReverbReturn`、`AutoMixStyle8Filter`、`AutoMixTimePitch`（AUNewTimePitch 移植，未接线）。
- 参考分析（`analysis/`）：`AutoMixMelFrontend`、`AutoMixLoudnessCurve`、`AutoMixStructurePeaks`、`AutoMixInstrumentActivity`（vocal/drum/bass 激活 + 区间后处理）。
- 参考集成（`integration/`）：`ReferenceAdapter`（`ReferenceTrack` → `TransitionInfo` → `PlannerInput` → `plan`/`fallbackPlan`/`PureDataRenderer`；含 genre 兜底重试与诊断）、`StyleScalars`（区域 bpm / `dynamic_beat_length`）、`tonalityTag`（Apple key 字符串→调性门）。
- 运行：`./gradlew test`（JDK 17）。当前环境若只有 JDK 21，可临时把 `jvmToolchain(17)` 改成 `jvmToolchain(21)` 本地验证后再改回。183 个测试（1 个 mel 对拍用例需要真实音频 fixture，缺失时 skip）。
- 注意：`RateSchedule` 文件头旧注释「Not wired into playback yet」已过期——客户端 `am-client` 已把它接到双 deck 速率表；本次同步未改该注释以免与上游 diff 噪声混杂。
