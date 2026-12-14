# dig-stability：beatStabilityMap 的结构与用法

## 1. 类型与字段（已用修正后的 fieldmd 解析确认）

Swift FieldRecord 的字段名在 record+8（不是 +0），按此解析 `__swift5_fieldmd` 得到：

```
BeatStabilityMap        { regions }                                  // nf=1
BeatStabilityMapRegion  { startEvent, endEvent, timeSignature, averageTempo }   // nf=4
```

（早先按 reflstr 顺序猜的 `stableTimeSignature/stableBarDuration/firstBar/barsExcludingFirst` 应属于别的类型——它们出现在同一段 reflstr 但不在这个描述符里。之前把 record+0 当字段名导致名字全是乱码，现已修正：脚本 `music-app/swift_fields2.py`。）

相关事件类型字段（同一段 reflstr）：`songTime / beatIndex / downbeatIndex / segmentIndex / sectionIndex`，枚举 case：`beat / downbeat / segmentBoundary / sectionBoundary`。
同一段还能看到：`BeatRange { startEvent, endEvent }`、`DownbeatRange`、`SectionRange`、`SegmentRange` 等。

## 2. 用法（日志原文）

```
Scaled region: None. Beat stability required but stable scaled bar range not identified.
Shifted region: None. Beat stability required but shifted bar range not identified.
Shifted region: None. Beat stability required but stable shifted bar range not identified.
Matching bar count compatibility: Incompatible. Matching bar count = %ld. Minimum compatible matching bar count = %ld.
Maximum bar count: %{public}ld. Reduced to minimum bar count due to significant outgoing skipped beats.
Outgoing skipped beat count = %{public}ld. Maximum insignificant outgoing skipped beat count = %{public}ld.
```

归纳：

1. 「beat stability 被要求」是**样式/策略级**的开关（某些样式要求稳定区间，其余不要求）。
2. 要求时，候选必须落在 `BeatStabilityMap.regions` 给出的 stable bar range 内；对缩放后（scaled）与位移后（shifted）两套 bar range 都做检查。
3. 缺失稳定区间 → 该候选直接不可用（`None` 分支）。
4. 另有两组阈值：`minimum compatible matching bar count`、`maximum insignificant outgoing skipped beat count`（用来缩短 maximum bar count）。

## 3. 结构含义推断

- `stableBarDuration`：一个稳定小节的标准时长（秒），用于判断 tempo 是否稳定；
- `firstBar` / `barsExcludingFirst`：稳定区间在 bar 网格上的位置描述（第一根 bar 与之后 bar 数），说明稳定区间按 bar 计数而不是按时间戳；
- `stableTimeSignature`：拍号也纳入稳定性（与 TempoCompatibility 里的 time-signature 相等检查相呼应：`TahoeBeatCompatibility` 说「first time signature 相等才兼容」）。

## 3.1 "Beat stability required" 的来源（第三轮）

日志所在的函数（`0x2c0b4c920`，唯一调用点 `0x2c0b601a0`）接收一个布尔参数 `w3`：

```
2c0b60188: add  x0, x24, #0x58
2c0b6018c: ldr  w9, [x19, #0xc]
2c0b60190: and  w3, w9, #0x1        ; ← 布尔标志，疑似 requireBeatStability
2c0b60198: mov  x1, x22
2c0b6019c: mov  x2, x23
2c0b601a0: bl   0x2c0b4c920
```

即稳定性要求由调用方经 `w3` 传入，来自某结构体偏移 `+0xc` 的最低位；该结构体的填充处（决定哪个 strategy 置位）尚未追到。

## 4. 未解

- ✅ 字段已确认（§1）：BeatStabilityMap{regions} / BeatStabilityMapRegion{startEvent,endEvent,timeSignature,averageTempo}
- 哪些 strategy 置位 `requireBeatStability`（§3.1 的 [x19+0xc] bit0 来源）
- skipped beat 阈值与 minimum compatible matching bar count 的取值（已定位日志调用点 0x2c0b6b428 / 0x2c0b81b90，常量尚未解出）
- `Maximum bar count` 归约逻辑的完整分支

---

## 5. 第四轮：requireBeatStability 的来源（S2）

### 5.1 结论：它是**每个 strategy 特化时的编译期常量**，不是运行时配置 [证实]

追法：0x2c0b4c920 的布尔参数 w3 在调用点 0x2c0b601a0 来自 `ldr w9,[x19,#0xc]; and w3,w9,#1`。
再往上一层，0x2c0b601a0 所在函数 **0x2c0b5fcfc** 的 prologue 是：

```asm
2c0b5fcfc: pacibsp
2c0b5fd14: sub  sp, sp, #0x2a0
2c0b5fd18: mov  x19, sp
2c0b5fd20: str  w1, [x19, #0xc]        ; ← [x19+0xc] 就是 w1（第 2 个参数）
2c0b5fd24: str  x0, [x19, #0x10]
```

即 0x2c0b5fcfc 的签名是 `(x0: 输入, w1: requireBeatStability, x8: 返回)`，[x19+0xc] 只是参数溢出槽。

0x2c0b5fcfc 的全部 5 个调用点（无一例外）都传**常量**：

| 调用点 | w1 | 所在函数 | 证据 |
|---|---|---|---|
| 0x2c0b6983c | **1** | 0x2c0b69580–0x2c0b69f18 | 0x2c0b69834 `mov w1,#0x1` |
| 0x2c0b6f070 | **1** | 0x2c0b6edb0–0x2c0b6f768 | 0x2c0b6f068 `mov w1,#0x1` |
| 0x2c0b747cc | **0** | 0x2c0b74510–0x2c0b74ea8 | 0x2c0b747c4 `mov w1,#0x0` |
| 0x2c0b78638 | **0** | 0x2c0b78540–0x2c0b78bd4 | 0x2c0b78630 `mov w1,#0x0` |
| 0x2c0b82fe4 | **1** | 0x2c0b82d18–0x2c0b83758 | 0x2c0b82fd8 `mov w1,#0x1` |

这 5 个函数都是 **bar/region 族候选生成实现**：
- 其中 4 个（69580 / 6edb0 / 74510 / 82d18）是同一泛型算法的特化——日志串地址完全相同
  （"Candidate result. Candidate region pair = %s."、"No candidate result. Scaled candidate region pair not identified."、
  "Style ID = %{public}ld. Score = %{public}f."，见 §2），参数布局也一致；
- 第 5 个（0x2c0b78540）是 **shifted 变体**：日志 "Candidate result: None. Scaled/Shifted candidate region pair not identified."
  （即 §2 里 "Shifted region: None. Beat stability required but ..." 的来源），且它的 (a,b,c) 还带 −0.25/−0.5 前移
  （dig-loudness.md §12.4 的 tag 0x10/0x14 分支就在它的调用者 0x2c0b783ec 里）。

⇒ **"Beat stability required" 不是某个配置对象在运行时置位，而是 3 个 strategy 特化把 1 写死、2 个把 0 写死**。
复现时按 per-style 常量处理即可（Bar 族 3 个模板 true / 2 个 false）。

### 5.2 卡点：函数→strategy 名字的映射 [未闭环 → **已在 §8 解决**]

> 第五轮（task-16）换角度后已把 5 个函数逐一映射到具体 strategy（见 §8），本节保留原始卡点记录。

要把 69580/6edb0/74510/82d18 对到 BeatMatchedDance / BeatMatchedHipHop / BeatMatchedPop /
BeatMatchedFilteredCrossFade，需要它们的协议 witness 表。已做全量检索，均**无命中**：

- 镜像内 `__const` / `__constg_swiftt` / `__swift5_assocty` / `__swift5_proto` / `__swift5_typeref`
  里没有这 5 个地址的 8 字节绝对指针；
- 也没有 "4 字节相对指针" 指向它们（逐个 4 字节扫描 va+d==target）；
- `.79.dylddata`（648 MB，mmap 全量 find）里也没有 8 字节绝对指针。

说明引用走的是认证指针（`autda/pacia` 或 chained-fixup auth 形式）/其它镜像，且镜像符号表被 redacted（3094/3331），
本镜像内不可达。**影响有限**：requireBeatStability 的取值域与语义已确定（per-strategy 常量），只是无法把 3 个 true
精确对应到具体样式族；建议在实现里用"Bar 族默认 true，纯 CrossFade/Fallback 默认 false"的可注入表。

---

## 6. 第四轮：阈值常量（S3）

### 6.1 minimum compatible matching bar count = **8** [证实]

日志 "Matching bar count compatibility: Incompatible. Matching bar count = %ld. Minimum compatible matching bar count = %ld."
（oslog VA 0x2c0c1bfb0）两个 xref：0x2c0b6b464、0x2c0b71178。两处的参数构造完全一致：

```asm
2c0b6b43c: adrp x8, 0x2c0bec000
2c0b6b440: ldr  d0, [x8, #0x850]        ; 打包缓冲的 leading 槽
2c0b6b444: str  s0, [x0]
2c0b6b448: stur x22, [x0, #0x4]         ; 第 1 个 %ld = 实际 matching bar count
2c0b6b44c: mov  w8, #0x800
2c0b6b450: strh w8, [x0, #0xc]
2c0b6b454: mov  w8, #0x8                ; ← 阈值 8
2c0b6b458: stur x8, [x0, #0xe]          ; 第 2 个 %ld = minimum compatible matching bar count
```

0x2c0b71168 处同样 `mov w8,#0x8` / `stur x8,[x0,#0xe]`。
交叉印证：macOS 参考实现里 Style 9 的门控是 `matched_bars > 7`（等价于 >= 8，And-Mix `tempo_relationship.c` 的
`am_apple_style9_score` 因子 `matched_bars > 7 ? 1 : 0`），Style 8 又是 `bar_count / 8.0` —— 都以 8 为基准。

### 6.2 归约到 minimum 的逻辑：minimum 也是 **8** [证实]

"Maximum bar count: %{public}ld. Reduced to minimum bar count due to significant outgoing skipped beats. ..."
（oslog VA 0x2c0c1df90，xref 0x2c0b81b90）所在函数 0x2c0b816fc–0x2c0b81da8 里：

```asm
2c0b81864: cmp  w24, #0x1
2c0b81868: mov  w8, #0x8                ; 8
2c0b8186c: csel x27, x8, x27, eq        ; 标志位为 1 -> 上限取 8
...
2c0b818c8: mov  x0, x25
2c0b818cc: bl   0x2c80d5c30
2c0b818d0: cmp  w22, #0x1
2c0b818d4: mov  w8, #0x8
2c0b818d8: csel x20, x8, x20, eq        ; helper 返回 .none -> 也回落到 8
```

⇒ "缩到 minimum bar count" 的 minimum 与 §6.1 的 8 是同一个常量。

### 6.3 maximum insignificant outgoing skipped beat count [部分闭环]

同一日志的第 3 个 %ld 参数取自 `mov w8,#0x2; str x8,[x26,#0x18]`（0x2c0b81b6c–70），
同一 32 字节参数缓冲里另外两个槽是立即数 1（0x2c0b81b44 `mov w20,#0x1` / `stur x20,[x0,#0x4]`）
和运行时值（0x2c0b81b58 `ldr x8,[x19]` / `stur x8,[x26,#0xe]`）。
参数顺序与 leading 字节未完全对齐，**建议取 2**（即 skipped beat count > 2 视为显著 → maxBar 降到 8）[推断，中等置信]。
卡点：该函数内没有 "skipped vs 阈值" 的直接比较（阈值比较可能在调用方 0x2c0b81278 所在函数或 beat map 侧）；
And-Mix 里完全没有 skipped-beat 归约逻辑（它只有 renderer 的 skipped frames），无参考值可交叉验证。
下一轮可直接在 0x2c0b81000–0x2c0b816fc 找 `cmp` + `b.` 的支配关系来定序。

---

## 7. 第四轮：vocalActivity 的 kind 枚举

- **枚举定义** [证实]：`VocalActivityKind` 三例，顺序 singing / speech / rapping（`__swift5_reflstr` 行 779-781，
  紧跟在 `VocalActivityMapRegion { songTimeRange, vocalActivity } / VocalActivity { kind, strength }` 之后）；
  Swift 无原始值枚举按声明顺序即 rawValue 0/1/2。
- **判定里不用 kind** [证实]：扫描两个 vocal 相关函数范围
  （leadingVocals 0x2c0b61400–0x2c0b61a80；vocal relationship 0x2c0b71200–0x2c0b71a48），
  `cmp w?,#0x0/0x1/0x2` 命中数为 0；只有 strength 的 `cmp w19,#0x3` / `#0x5`（§ dig-loudness §7）
  与 Optional 判别。vocal relationship 函数只做区间/存在性判断。
- **交叉印证** [证实]：And-Mix 的 `TahoeVocalInterval(double startSeconds, double endSeconds, int strength)`
  **没有 kind 字段**——macOS 侧移植时也判定 kind 不参与逻辑。
- ⇒ 复现建议：数据模型保留 kind（singing=0/speech=1/rapping=2，只用于展示/诊断），
  门控与打分一律只用 `strength >= 3 && strength != 5` 与区间关系；不要引入"speech 不算 vocal"之类的额外规则，
  27.2.1 的二进制里没有这种区分。


### 6.4 补充（lead，第五轮）：cmp x27,#0x2; b.gt 直接可见

在 0x2c0b816fc 函数体内（0x2c0b817cc）找到直接比较：

```
2c0b817cc: cmp  x27, #0x2
2c0b817d4: b.gt 0x2c0b818e0      ; skipped > 2 → 走归约/告警路径
```

与日志里「Maximum insignificant outgoing skipped beat count」的立即数 2（0x2c0b81b6c）吻合，阈值判定为 skipped > 2 视为显著（置信度升为高）。

---

## 8. 第五轮（task-16）：5 个函数 → strategy 名的完整映射

换的角度：**不找调用者，找 conformance**。`__swift5_proto` 里每个协议一致性描述符（16 字节）的
`witnessTable` 相对指针能直接给出该类型的 witness 表；witness 表落在 `.79.dylddata`（不是 __TEXT），
用 cache2 读出来就是 **每项 8 字节的绝对函数指针**。这一步打通了上一轮卡住的整条链。

### 8.1 Step 1：`__swift5_proto` → strategy 的 witness 表（0x2dd7bfxxx，在 .79.dylddata）

`ProtocolConformanceDescriptor = { protocol: rel, typeRef: rel, witnessTable: rel, flags }`；
typeRef 解析到的描述符地址再对 `__swift5_types` 的名字表（swift_fields.TYPES）即可命名。命中：

| 类型（witness 表） | conformance | witness 表 VA | +0x60 槽（方法） |
|---|---|---|---|
| BeatMatchedDanceCandidateGenerationStrategy | 0x2c0bee8bc | 0x2dd7bf818 | **0x2c0b671d0** |
| BeatMatchedFilteredCrossFadeCandidateGenerationStrategy | 0x2c0bee938 | 0x2dd7bf9e8 | **0x2c0b671ec** |
| BeatMatchedHipHopCandidateGenerationStrategy | 0x2c0bee9a0 | 0x2dd7bfbb8 | **0x2c0b67230** |
| BeatMatchedPopCandidateGenerationStrategy | 0x2c0beea0c | 0x2dd7bfc98 | **0x2c0b67274** |
| DeadAirRemovalCandidateGenerationStrategy | 0x2c0beea6c | 0x2dd7bfd78 | 0x2c0b672b8 |
| FallbackCrossFadeCandidateGenerationStrategy | 0x2c0beead0 | 0x2dd7bfe08 | 0x2c0b672e8 |
| SmartCrossFadeCandidateGenerationStrategy | 0x2c0beeb2c | 0x2dd7bfe98 | 0x2c0b67318 |
| SoftSkipCandidateGenerationStrategy | 0x2c0beeb84 | 0x2dd7bff28 | **0x2c0b67348** |

（表结构：+0x00 conformance 指针、+0x08 公共 thunk 0x2c0ae17d4、+0x10..+0x58 共 9 项都指向
libswiftCore 的 0x181e5834c（默认实现/共享 thunk）、+0x60 才是各自的候选生成方法。）

### 8.2 Step 2：witness 方法 → 5 个目标函数（闭包指针）

每个 witness 方法是一个薄封装，把「候选生成实现」作为函数指针（pacia 签名的闭包）传给通用 helper：

| strategy | witness 方法 | 传给谁 | 目标函数 |
|---|---|---|---|
| **BeatMatchedDance** | 0x2c0b671d0 | `bl 0x2c0b669a4`（Dance 专用 helper，唯一调用者 0x2c0b671e0）；helper 在 **0x2c0b669f8** 把 x6 = **0x2c0b69580** 传给 0x2c0b667e0 | **T1 = 0x2c0b69580** |
| **BeatMatchedFilteredCrossFade** | 0x2c0b671ec | x4 = **0x2c0b6edb0**（0x2c0b67210 处 adrp/add）→ `bl 0x2c0b66a90`（通用 helper 把 x4 当策略闭包再传给 0x2c0b667e0） | **T2 = 0x2c0b6edb0** |
| **BeatMatchedHipHop** | 0x2c0b67230 | x4 = **0x2c0b74510**（0x2c0b67254）→ `bl 0x2c0b66a90` | **T3 = 0x2c0b74510** |
| **BeatMatchedPop** | 0x2c0b67274 | x4 = **0x2c0b77a3c**（Pop 的 gen，0x2c0b67298）、x3 = 0x2c0b76338 → `bl 0x2c0b66a90` | 见下（T4 在 Pop 链内部） |
| **SoftSkip** | 0x2c0b67348 | x4 = **0x2c0b82d18**（0x2c0b6736c）→ `bl 0x2c0b66a90` | **T5 = 0x2c0b82d18** |

验证方法：`adrp+add` 全量扫描，5 个函数的**全部**代码引用只有 4 处，且一一对应上表
（0x2c0b669f8→T1、0x2c0b67210→T2、0x2c0b67254→T3、0x2c0b6736c→T5）；T4 只有 1 个 `bl`（0x2c0b783ec）。

**T4（0x2c0b78540）的位置**：Pop 的 gen 0x2c0b77a3c 内 0x2c0b77cf8 `bl 0x2c0b780c0`
（函数 0x2c0b780c0–0x2c0b7853c，就是 §12.4 里 -0.25*x5/样式 tag 分支所在的那个函数）；
它在 **0x2c0b783ec** 调 T4（w5 = 2 或 1）。⇒ T4 是 **Pop 链路的 scaled/shifted 候选生成辅助函数**，
不是顶层 gen，但它是 Pop 链路里**唯一**调用 0x2c0b5fcfc 的地方，且传 w1 = 0。

### 8.3 结论：requireBeatStability 映射表 [证实]

| strategy | 目标函数 | requireBeatStability | 对应 style id |
|---|---|---|---|
| **BeatMatchedDance** | T1 0x2c0b69580 | **true (1)**（0x2c0b69834 传 1） | 17, 19 |
| **BeatMatchedFilteredCrossFade** | T2 0x2c0b6edb0 | **true (1)**（0x2c0b6f068 传 1） | 8, 9, 12（族名对应 BM-Filter*） |
| **SoftSkip** | T5 0x2c0b82d18 | **true (1)**（0x2c0b82fd8 传 1） | 非风格族（soft-skip/splice 特性） |
| **BeatMatchedHipHop** | T3 0x2c0b74510 | **false (0)**（0x2c0b747c4 传 0） | 15, 18 |
| **BeatMatchedPop** | Pop 链（gen 0x2c0b77a3c → helper 0x2c0b780c0 → T4 0x2c0b78540） | **false (0)**（0x2c0b78630 传 0） | 16, 20 |

**style id 证据**：
- Pop = {16, 20} **[证实]**：Pop 链路 0x2c0b780c0 里 `cmp x8,#0x10`（0x2c0b78398）/`cmp x8,#0x14`（0x2c0b783a0），
  T4 里也重复了同样的 0x14/0x10 比较（0x2c0b78adc / 0x2c0b78ae4）；0x10=16「Pop - Delay out」、0x14=20「Pop - Reverb」。
- 其余族 **[高置信，来自 And-Mix 26B131 的 StrategyFamily]**：
  `And-Mix/stage2/android/src/TahoePlanner27.java:50-56`：
  `BEAT_MATCHED_DANCE = {17,19}`、`BEAT_MATCHED_FILTERED = {8,9,12}`、`BEAT_MATCHED_HIPHOP = {15,18}`、`BEAT_MATCHED_POP = {16,20}`。
  与 iOS 的 Pop 比较（16/20）完全一致，故直接采用。
- iOS 27.2.1 的 TransitionStyles.json 共 24 条（0–22 + 33/44）；其中 BM 族有 5–14，但 26B131 的 filtered 族只列 8/9/12，
  说明 5/6/7/10/11/13/14 在 26B131 里可能走别的族或独立策略；iOS 的 8 个候选生成策略里另有
  SmartCrossFade / DeadAirRemoval / FallbackCrossFade，未逐一比对 style 集合（不影响 requireBeatStability 结论：
  这 3 个策略的 witness 方法都走 0x2c0b66b74，**没有** x4 候选生成闭包，也从未调用 0x2c0b5fcfc）。

### 8.4 对实现的最终口径

- `requireBeatStability = true`：**Dance(17,19)、FilteredCrossFade(8,9,12)、SoftSkip**
- `requireBeatStability = false`：**HipHop(15,18)、Pop(16,20)**
- 其余族（SmartCrossFade/DeadAir/Fallback）不经过这条稳定性检查。

配合 §6.1 的阈值 8、§6.2 的 reduced→8、§6.3 的 skipped-beat 阈值（建议 2），即可完整复现
"Beat stability required" 分支与 "Reduced to minimum bar count" 分支。

