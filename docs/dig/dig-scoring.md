# dig-scoring.md — iOS 27.2.1 style base 权重与 factor 结构（反汇编实证）

> 目标：判定 And-Mix Java(26B131) 的 100/50/20 与 C(25G83/25A354) 的 10/15/10 谁与 **iOS 27.2.1** 一致。
> 证据：`cache-text/_SonicKit_MusicKit`（__TEXT/__const 已 carve）+ `/tmp/ma.asm`。
> 置信度：**[已证实]** = 指令/常量字节级；**[高置信]** = 多条独立指令一致；**[推断]** = 由结构推断。

## 0. TL;DR（直接回答 lead 的四个疑问）

| 疑问 | 答案 | 置信度 |
|---|---|---|
| 50.0 到底有没有？ | **有**，但**不在 __const**：它是 `mov x8, #0x4049000000000000; fmov d1, x8` 的**立即数**（3 处）。所以按 double 扫描 __const 必然找不到 | [已证实] |
| 15.0 用在哪？ | 本镜像**没有任何代码引用** `__const 0x2c0bf39b8` 的 15.0（全镜像 ldr/ldp 引用扫描为 0 处）→ 不是 iOS 27.2.1 的 base | [已证实] |
| 10.0 / 100.0 呢？ | 都是**真实 base**：10.0 用于另一族 style（fn `0x2c0b7f1ec`/`0x2c0b82d18`），100.0 用于 style 15/18（fn `0x2c0b75570`） | [已证实] |
| 谁和 iOS 一致？ | **base 值与 Java(26B131) 完全一致**（8/12=20、9=50、17=75、19=17）；C 的 10/15 是**旧版本**（25G83/25A354）。但 **factor 结构比 Java 复杂**（4~6 个因子，含 bar 比例），Java/C 都不完整 | [已证实] |

## 1. 评分合并函数 `0x2c0b65adc`（score = base×∏factors + 0.001×overlap）

14 个调用点共用这一个函数，签名（寄存器级）：

```asm
2c0b65aec: mov  v8, v1          ; d8 = d1 = base
2c0b65af0: mov  v9, v0          ; d9 = d0 = overlap
2c0b65af4: ldr  x8, [x0, #0x10] ; 因子个数（结构体头）
2c0b65b00: add  x10, x0, #0x20  ; 因子数组起始
2c0b65b04: ldr  d0, [x10, x9, lsl #3]
2c0b65b0c: fmul d8, d8, d0     ; base *= factor[i]
2c0b65b18: ...
2c0b65b20: ldr  d0, [x8, #0x5a8]   ; 0.001  (__const 0x2c0bee5a8)
2c0b65b24: fmul d0, d9, d0         ; 0.001 * overlap
2c0b65b28: fadd d0, d0, d8         ; + base*∏factors
2c0b65b2c: fcmp d8, #0.0
2c0b65b30: fcsel d0, d0, d8, gt     ; 只在正分时加 overlap 项
```

→ **`score = base × ∏factors`；若 `score > 0` 再加 `0.001 × overlap`**。与 C 的 `am_apple_candidate_score()` 逐行等价，也与 Java `combineScore()` 等价（Java 的 endpointDifference 就是这个 overlap）。**[已证实]**

因子数组结构（调用点构造）：`+0x10` = 个数，`+0x20` 起 = double 数组。两个“个数常量”来自 __const：

| 地址 | 内容 | 用于 |
|---|---|---|
| `0x2c0bed580` | `(6, 12)` → **6 个因子** | style **9** 分支（`ldr q0,[x8,#0x580]` @`0x2c0b6ff84`） |
| `0x2c0bebf70` | `(4, 8)` → **4 个因子** | style **8/12/17/19**（@`0x2c0b6ff78`、`0x2c0b6a020`） |

## 2. base 常量逐项取证

| style | base | 证据（地址 + 指令） | 置信度 |
|---|---|---|---|
| **8** | **20.0** | `0x2c0b70458: fmov d1, #20.0`（style-8 分支经 `0x2c0b703a4` 汇入的共享收尾） | [已证实] |
| **9** | **50.0** | `0x2c0b6ff8c: mov x8,#0x4049000000000000`（=50.0）→ `0x2c0b6ff90: str x8,[x19,#0x18]`；style-9 分支 `0x2c0b702e8: ldr d1,[x19,#0x18]` | [已证实] |
| **12** | **20.0** | 分派 `0x2c0b70184: cmp x8,#0xc; b.ne …; bl 0x2c0b705fc`；该体内 `0x2c0b7091c cmp x22,#9` + `0x2c0b70920 mov x8,#0x4049…(50.0)` + `0x2c0b70928 fmov d2,#20.0` + `fcsel d1,d1,d2,eq` → **非 9 即 20.0** | [已证实] |
| **17** | **75.0** | `0x2c0b6a02c: ldr d0,[x8,#0x850]`（`__const 0x2c0bee850` = 75.0）→ `str d0,[x19,#0x18]`；style-17 分支 `0x2c0b6a40c: ldr d1,[x19,#0x18]` | [已证实] |
| **19** | **17.0** | `0x2c0b6a2d4: fmov d1, #17.0`（style 19 分支 `cmp x25,#0x13` @`0x2c0b6a1f8`） | [已证实] |
| **15 / 18** | **100.0** | fn `0x2c0b75570`：`0x2c0b759a4 mov x8,#0x4059000000000000`（=100.0）→ `fmov d1,x8`；分派 `0x2c0b759c4 cmp x8,#0x12`(18)、`0x2c0b759d0 cmp x8,#0xf`(15) | [已证实] |
| **16 / 20** | **50.0** | fn `0x2c0b78540`：`0x2c0b78abc mov x8,#0x4049000000000000`（=50.0）；分派 `0x2c0b78adc cmp #0x14`(20)、`0x2c0b78ae4 cmp #0x10`(16) | [已证实] |
| 另一族 | **10.0** | fn `0x2c0b7f1ec`（4 个调用点 `0x2c0b7f39c/0x2c0b7f478/0x2c0b7f53c/0x2c0b7f640`）与 fn `0x2c0b82d18`（`0x2c0b8332c`） | [已证实] |
| 另一族 | **1.0** | fn `0x2c0b79300`（`0x2c0b7a22c`）、`0x2c0b7ad20`（`0x2c0b7b7b0`） | [已证实] |
| — | **15.0 未使用** | `__const 0x2c0bf39b8` 全镜像 0 处 ldr 引用 | [已证实] |

补充常量：
- `0x2c0bee848` = **0.16**（tempo tight 阈值，`ldr d8/d12,[x8,#0x848]`）
- `0x2c0bee8d0` = **0.287**（expanded 阈值；dig-tempo 已定）
- `0x2c0bee850` = **75.0**；`0x2c0bee5a8` = **0.001**
- `0.75`（vocals 因子）**不是** __const 常量，是 `fmov d9,#0.75` 立即数，全镜像 8 处（fn `0x2c0b69f1c/0x2c0b6fe64×2/0x2c0b705fc/0x2c0b74eac/0x2c0b75570…`）

## 3. 各 style 的 factor 列表

### 3.1 style 8 —— 4 因子，base 20.0（≈C 的 style8，但 base 不同）

```asm
2c0b702f0: (style 8 入口)
2c0b70300: bl 0x2c0b71a4c           ; tempo 标签（d0=0.16 tight）
2c0b70308: cmp w8,#0xfb
2c0b7030c: fcsel d10, d11(1.0), d12(0.0), hi   ; f0: tempo
2c0b7031c: bl 0x2c0b61474           ; leadingVocals?
2c0b70324: fcsel d15, d9(0.75), d12(1.0), ne   ; f1: 0.75
2c0b70348: ldrb w8,[x19,#0x289]     ; 3 态（relationship）
2c0b70358/0x2c0b70368/0x2c0b70398..  ; bars 调整：×2 / ÷2 / ÷4
2c0b703ac: scvtf d0,x8; scvtf d1,x22; fdiv d14,d0,d1   ; f2: (bars/4)/n  ← bar 比例
2c0b703d0: bl 0x2c0b62090          ; trailing loudness ratio
2c0b703e0: fcsel d13, d12(1.0), d0, eq                ; f3: loudness
2c0b70420..: 结构体 {count=4, f0..f3}
2c0b70458: fmov d1,#20.0           ; base
2c0b70460: bl 0x2c0b65adc          ; combine
```
→ **4 个因子：tempo、vocals(0.75)、bar 比例、loudness**。与 C `am_apple_style8_score()` 的 4 因子**结构一致**，但 base 是 **20.0 而非 10.0**。

### 3.2 style 9 —— **6 因子**，base 50.0（≈C 的 style9 结构，base 50 而非 15）

```asm
2c0b701e4: bl 0x2c0b71a4c   -> fcsel d10  ; f0 tempo(0.16)
2c0b701fc: bl 0x2c0b70a24               ; f1 (布尔/比例)
2c0b70204: bl 0x2c0b70ef8   -> fcsel d13  ; f2 布尔
2c0b7021c: bl 0x2c0b71200   -> cmp w8,#1; fcsel d14 ; f3 布尔
2c0b70238: bl 0x2c0b61474   -> fcsel d15  ; f4 vocals 0.75
2c0b70254: bl 0x2c0b62090   -> fcsel d9   ; f5 loudness ratio
2c0b702b0: stp d10,d0,[x0,#0x20]; stp d13,d14,[x0,#0x30]; stp d15,d9,[x0,#0x40]
2c0b702e8: ldr d1,[x19,#0x18]  ; base = 50.0
2c0b702ec: b 0x2c0b7045c       ; -> combine(0x2c0b65adc)
```
→ 6 个因子（count 常量 `0x2c0bed580` = 6 已印证）。**C 的 6 因子结构（speed/eligibility/matched_bars/crossing/vocals/loudness）在这里对得上形状**，只是 base 用 50.0 而非 15.0。

### 3.3 style 12 —— 4 因子，base 20.0

函数 `0x2c0b705fc`（唯一调用者 `0x2c0b701a8`，属 style 12 分支）：
```asm
2c0b70804: ldr d0,[0x2c0bee848]   ; 0.16
2c0b70814: bl 0x2c0b71a4c         ; -> w26 (tight)
2c0b70820: ldr d0,[0x2c0bee8d0]   ; 0.287
2c0b70830: bl 0x2c0b71a4c         ; -> w8 (expanded)
2c0b70838: cmp w8,#0xfb; ccmp w26,#0xfc,#0x0,ls
2c0b7084c: fcsel d8, 0.0, 1.0, lo ; f0 双阈值 tempo（语义见 §6 待核）
2c0b70860: bl 0x2c0b70ef8 -> fcsel d10  ; f1
2c0b70870: bl 0x2c0b61474 -> fcsel d11(0.75/1.0) ; f2 vocals
2c0b70890: bl 0x2c0b62090 -> fcsel d9  ; f3 loudness
2c0b7091c: cmp x22,#9; fcsel d1, 50.0, 20.0, eq ; base
```

### 3.4 style 17 / 19 —— 4 因子，base 75.0 / 17.0

函数 `0x2c0b69f1c`（分派 `cmp x25,#0x11` / `#0x13`）：
- **style 17**：因子 = tempo(0xfb)、**F1 调性 0/1**（`0x2c0b6a348 bl 0x2c0b6a624` + `fcsel d12,1.0,0.0,ne`）、0.75 vocals、loudness；base 75.0（`0x2c0b6a02c`）。
- **style 19**：因子 = tempo、`0x2c0b6b4ec`、0.75、`0x2c0b61474`；base 17.0（`0x2c0b6a2d4`）。

## 4. 三方对照

| style | Java(26B131) | C(25G83/25A354) | **iOS 27.2.1（本文件）** | 结论 |
|---|---|---|---|---|
| 8 | 20.0 × vocals × loudness | **10.0** × [tempo, vocals, bar_factor, loudness] | **20.0** × [tempo, vocals, **bar 比例**, loudness]（4 因子） | base 同 Java；**因子同 C** |
| 9 | 50.0 × vocals × loudness | **15.0** × 6 因子 | **50.0** × **6 因子** | base 同 Java；因子同 C |
| 12 | 20.0 × vocals × loudness | **10.0** × 4 因子 | **20.0** × 4 因子 | base 同 Java |
| 17 | 75.0 × loudness | — | **75.0** × 4 因子（含调性） | 一致 |
| 19 | 17.0 × vocals | — | **17.0** × 4 因子 | 一致 |
| 15/18 | 100.0（default） | — | **100.0** | 一致 |
| 16/20 | 100.0（default） | — | **50.0** | **Java 错**（default 兜底把 16/20 也算成 100） |
| 其他族 | 100.0 | — | **10.0 / 1.0** | **Java 错** |

## 5. Kotlin Scorer 是否要改 —— **要，但只改因子结构，不改 8/9/12/17/19 的 base**

1. **base 表**：`8→20, 9→50, 12→20, 17→75, 19→17` 保留（与 iOS 一致）；但 `else -> 100.0` 需改成显式表：
   `15, 18 → 100.0`；`16, 20 → 50.0`；其余未知族 → `10.0`（另有 1.0 的族，暂列常量表待定）。
2. **因子结构**：现在只乘 `vocals × loudness`，iOS 是 **4 因子（8/12/17/19）/ 6 因子（9）**：
   - style 8/12 必须补 **bar 比例因子** `(bars/4)/n`（`0x2c0b703ac`，含 relationship 3 态的 ×2/÷2/÷4 调整）；这是唯一会**改变量级**的缺口。
   - style 9 必须补 2 个布尔/比例因子（`0x2c0b70ef8`、`0x2c0b71200` 的返回值，对应 C 的 eligibility / matched_bars / crossing 家族，具体语义待定）。
   - style 17 的调性因子已实现（tonalityGatedStyles={17}）✓。
3. **0.001×overlap** 项：现有 `combine()` 正确（`0x2c0b65b20`–`0x2c0b65b30` 逐指令一致）。
4. 建议把 `Scorer.combine(base, vocals, loudness, endpointDiff)` 改成 `combine(base, factors: DoubleArray)`，与二进制同构（`score = base*∏f + 0.001*overlap`），便于逐 style 填因子。

## 6. 未解 / 待核

1. **[待核]** style 12 的双阈值 tempo 因子方向：`cmp w8,#0xfb; ccmp w26,#0xfc,#0x0,ls; fcsel d8,0.0,1.0,lo` 按字面语义是「expanded≤251 且 tight≥252 才 1.0」，与 dig-tempo 的读法相反 —— 需 tempo 侧复核（可能是“允许拉伸”位或两个阈值寄存器顺序）。
2. style 9 的 `0x2c0b70ef8` / `0x2c0b71200` 两个因子的确切语义（是否 = C 的 matched_bars>7 / crossing / eligibility）尚未钉死；可参照 C 的 6 因子顺序作为初始假设。
3. 未定位 15.0 的用途（本镜像无引用），可能属于 MediaPlaybackCore 或已废弃常量。
---

## 7. 第三轮补充（T15）：style 9 的两个因子 + 10.0/1.0 族的归属

### 7.1 style 9 因子 2 = **matched_bars > 7**（已证实）

函数 `0x2c0b70ef8`（style 9 分支在 `0x2c0b70204` 调用）内部：

```asm
2c0b71094: cmp  x22, #0x7          ; x22 = 匹配小节数（matched bars）
2c0b71098: b.le 0x2c0b710c4        ; <=7 -> 走“不显著/记录日志”路径，最终返回 0
2c0b7109c: mov  w0, #0x1           ; >7 -> 返回 1
2c0b710a0: b    0x2c0b711e4        ; 归位返回
...
2c0b711e0: mov  w0, #0x0           ; 其余路径返回 0
```
caller：
```asm
2c0b70204: bl  0x2c0b70ef8
2c0b70208: tst w0, #0x1
2c0b7020c: fcsel d13, d12(1.0), d11(0.0), ne   ; f2 = matched_bars>7 ? 1.0 : 0.0
```
→ **与 C 的 `matched_bars > 7 ? 1.0 : 0.0` 完全一致**（25A354 的对应因子）。**[已证实]**

### 7.2 style 9 因子 3 = `0x2c0b71200`：布尔“合格性/交叉”检查（中置信）

- 唯一返回点 `0x2c0b71914`，成功路径：`0x2c0b718f0: mov w20,#1; mov x0,x20` → **返回 1**；其余路径返回 0。
- 内部先做两次 witness 取值（`+0x60`、`+0x40` 槽）并 `cbz` 判空（`0x2c0b71398`、`0x2c0b7149c`），随后做时间/区间比对；没有任何 `cmp #0x7` 之类的小节阈值。
- caller：`0x2c0b70224 cmp w8,#1; 0x2c0b70228 fcsel d14, d11, d12, eq`，其中 **d11 = 0.0**（`0x2c0b6ff40 movi.2d v11,#0`）、**d12 = 1.0**（`0x2c0b6ff58 fmov d12,#1.0`）→ **返回 1 时因子 = 0.0，返回 0 时因子 = 1.0**。（**更正**：本节原写反了；第五轮 task-19 已用 d11/d12 初始化点钉死，并与 C 的 `crossing ? 0.0 : 1.0` 一致。）
- **位置对齐**：C 的 6 因子顺序 `[speed_tag, eligibility, matched_bars>7, crossing, vocals, loudness]`；iOS 的 6 因子顺序 `[tempo, arg-bool(w22), matched_bars>7, 0x2c0b71200, vocals(0.75), loudness]`。f2 已证实是 matched_bars>7，**因此 f3（`0x2c0b71200`）最可能对应 C 的 `crossing`**，而 iOS 的 f1（由调用参数 `w22` 的奇偶位决定，见 `0x2c0b6ff3c tst w22,#1` + `0x2c0b6ff60 fcsel`）对应 `eligibility`。
- 置信度：**中**（结构/位置高度吻合，但函数体未直接暴露 crossing 的几何条件）。

### 7.3 对 §2「另一族 10.0 / 1.0」的更正：它们**不是** style base

逐个检查四个函数的 `cmp` 立即数，**没有任何 style-id 分派**：

| 函数 | 大小 | 函数内 cmp 立即数 | 结论 |
|---|---|---|---|
| `0x2c0b7f1ec`（10.0） | 1316 | 无 | 纯策略实现，无 style 分派 |
| `0x2c0b82d18`（10.0） | 2628 | `#0x1` ×2 | 同上 |
| `0x2c0b79300`（1.0） | 4088 | `#0x1`, `#0x0` | 同上 |
| `0x2c0b7ad20`（1.0） | 2860 | `#0x1` ×3 | 同上 |

它们是被**策略对象**调用的：
- `0x2c0b7f1ec` 唯一直接调用点 `0x2c0b7de08`，位于策略实现 `0x2c0b7c764`（6756 B）内部；
- 其余三个通过 **构造器 thunk** 注入：`0x2c0b672b8 → 0x2c0b79300`、`0x2c0b672e8 → 0x2c0b7ad20`、`0x2c0b67348 → (0x2c0b80b04, 0x2c0b82d18)`；thunk 用 `pacia` 把函数指针传进 `0x2c0b66a90 / 0x2c0b66b74`（策略注册/构造）。
- 这些构造器又被一张 **strategy 描述符表**引用，表在 `__AUTH_CONST`：`0x2dd7bfd20 / 0x2dd7bfdd8 / 0x2dd7bfe68 / 0x2dd7bfef8 / 0x2dd7bff88`（步长 **0x90**），条目里带 Swift vtable/方法描述符（`0x2c0bfc02c…`）。**该表未完全解码 → 10.0/1.0 家族的 style id 仍未定**。

→ 修正 §2 表格中“另一族 10.0 / 1.0”两行：它们是**策略级 base**（同一策略内的子评分基准），不是 per-style base。Kotlin 侧**不要**把 10.0/1.0 当 style 兜底值。

### 7.4 顺带确认：style base 的族划分与 JSON 里的风格名完全对应

| 族 | style ids | base | TransitionStyles.json 名称 |
|---|---|---|---|
| Beat-matched (BM) | 8, 9, 12 | 20 / **50** / 20 | BM - Filter high to low / BM - Filter expansion / BM - Long filter high to low |
| Hiphop | 15, 18 | **100.0** | Hiphop - Delay out / Hiphop - Looping |
| Pop | 16, 20 | **50.0** | Pop - Delay out / Pop - Reverb |
| Dance | 17, 19 | **75.0** / **17.0** | Dance - Repeater / Dance - Any Key |

→ base 实际是**按策略族（风格族）**给的，不是按单个 style。这解释了为什么 Java 的“default 100.0”会错：Pop 族（16/20）应为 50.0。**[已证实]**（族→style id 由各函数内 `cmp` 分派给出）

### 7.5 对 Kotlin 的更新建议（在 §5 基础上）

1. base 表按**族**建模：`BM{8,9,12} = [20,50,20]`、`Hiphop{15,18}=100`、`Pop{16,20}=50`、`Dance{17,19}=[75,17]`；未列出的 style（0–7,10,11,13,14,21+）走**无评分/非 BM 策略**，不要用 100.0 兜底。
2. style 9 的 6 因子按 `[tempo(0.16), eligibility(bool 入参), matched_bars>7, crossing, vocals(0.75), loudness]` 填；其中 matched_bars>7 已证实，crossing 与 eligibility 的先后按 C 的顺序对齐（中置信）。
3. 10.0/1.0 不作为任何 style 的 base —— 它们属于策略内部子评分。

---

## 8. T17：bar 比例因子公式 + style 9 因子① 的真正来源

### 8.1 style 8/12 的 bar 比例因子（`0x2c0b70348`–`0x2c0b703ac`）

```asm
2c0b70328: add  x8, x19, #0x130
2c0b7032c: add  x20, x23, #0x58        ; 候选 incoming 的区间
2c0b70330: bl   0x2c0b64ed4            ; 取 incoming 区间副本
2c0b70334: add  x20, x19, #0x130
2c0b70338: bl   0x2c0b47cf8            ; -> x0 = 区间内的 beat 数（last-first）
2c0b7033c: mov  x20, x0
2c0b70340: add  x0, x19, #0x130
2c0b70344: bl   0x2c0b3b664            ; 释放副本
2c0b70348: ldrb w8, [x19, #0x289]      ; 三态 relationship（struct 偏移 +0xA9）
2c0b7034c: cbz  w8, 0x2c0b70398        ; ==0 -> x20/2
2c0b70350: cmp  w8, #0x1
2c0b70354: mov  w23, #0x8
2c0b70358: b.eq 0x2c0b703a4            ; ==1 -> 不变
2c0b7035c: (溢出守卫) 0x2c0b70368: lsl x20, x20, #1   ; ==2 -> x20*2
2c0b70398: mov  w8,#2; sdiv x20, x20, x8             ; ==0 -> x20/2
2c0b703a4: mov  w8, #0x4
2c0b703a8: sdiv x8, x20, x8            ; /4  -> beats/4 = 小节数（4/4）
2c0b703ac: scvtf d0, x8
2c0b703b0: scvtf d1, x22               ; x22 = 目标小节数（默认 8）
2c0b703b4: fdiv d14, d0, d1            ; bar_factor = (beats/4) / 目标小节数
```
**公式（已证实）**：

```
bar_factor = ( adjustedBeats / 4 ) / targetBars
adjustedBeats = beats * { relationship==0: 0.5, relationship==1: 1.0, relationship==2: 2.0 }
beats   = 0x2c0b47cf8(candidate.range)  = lastIndex - firstIndex（区间内 beat/事件数）
targetBars = (candidate.barsSpecified==1) ? 8 : candidate.field(+0x18)
> 置信度拆分：算术部分（/4、/target、三态 0.5/1/2）为 [已证实]；把 x20 解释为“beat 数”（而非小节数）为 [高置信]，依据是 ÷4 与默认 target=8 使 8 小节恰好得到 1.0。
```

- `x22` 的来源（`0x2c0b6ffc0`–`0x2c0b6ffcc`）：
```asm
2c0b6ffc0: ldur  x9, [x29, #-0xc8]     ; 候选记录 +0x18（期望小节数）
2c0b6ffc4: ldurb w10, [x29, #-0xc0]    ; 候选记录 +0x20（未指定标志）
2c0b6ffc8: cmp   w10, #0x1
2c0b6ffcc: csel  x22, x23(=8), x9, eq  ; 标志==1 -> 用默认 8，否则用记录值
```
- `beats` 的来源：`0x2c0b47cf8` 对候选区间做两次 witness 取值，末尾 `2c0b47dd0: subs x0, x21, x22` → **差值**（last−first），返回 beat/事件数。
- **与 C 的关系**：C 的 `bar_factor = bar_count / 8.0` 与这里 `(beats/4)/8` **等价**（4/4 拍时 beats/4 = 小节数，默认 target=8）→ C 的 bar_factor 就是 iOS 默认分支的特例。**[高置信]**
- **与 Java 的关系**：Java 的 `styleTwelveIncoming()` 里 `relationship==0 ? bars*2 : relationship==2 ? bars/2 : bars` 与 iOS **方向相反**（iOS：0→÷2、2→×2）。Java 那段用于“incoming 区间选取”，iOS 这段用于“bar 比例因子”，**语义不同不能直接对比**；但若 Java 的 relationship 取值定义（0/1/2）与 iOS 的 `[+0xA9]` 三态一致，则该处符号写反了 → **[待核]**。

### 8.2 style 9 因子①（原“eligibility”）= **调性兼容（F2 返回值）** —— 重要更正

调用点（父函数 `0x2c0b6edb0`，样式无关的统一入口）：
```asm
2c0b6f358: bl   0x2c0b6f76c            ; F2 = 调性/旋律兼容（同 dig-tonality §10.4）
2c0b6f35c: mov  x8, x0
2c0b6f360: add  x0, x19, #0x8e8
2c0b6f364: and  w2, w8, #0x1           ; ★ w2 = F2 返回的 bool
2c0b6f368: mov  x1, x28
2c0b6f36c: ldr  w3, [x19, #0x6c]
2c0b6f370: mov  x4, x20
2c0b6f374: mov  x5, x24
2c0b6f37c: bl   0x2c0b6fe64            ; 打分（styles 8/9/12）
```
被打分函数里：
```asm
2c0b6feb0: mov  x22, x2                ; x22 = 兼容 bool
2c0b6ff3c: tst  w22, #0x1
2c0b6ff40: movi.2d v11, #0000000000000000     ; 0.0
2c0b6ff58: fmov d12, #1.00000000              ; 1.0
2c0b6ff60: fcsel d0, d12, d11, ne            ; 兼容?1.0:0.0
2c0b6ff64: str  d0, [x19, #0x30]             ; factor 槽
2c0b702ac: ldr  d0, [x19, #0x30]             ; ★ 只有 style 9 分支读它
2c0b702b0: stp  d10, d0, [x0, #0x20]         ; factors[0]=tempo, factors[1]=兼容
```
**结论 [已证实]**：
- style 9 的 6 因子为 `[tempo(0.16), 调性兼容(F2), matched_bars>7, crossing, vocals(0.75), loudness]`。
- 也就是说 **style 9 确实有调性门**，但它是**乘法因子**（不兼容 → 因子 0 → 分数 0），而不是 `0x2c0b69f1c` 里 style 17 那种显式提前返回。
- 该兼容因子在 style 8 / style 12 分支**未使用**（`0x2c0b6ff64` 写一次，仅 `0x2c0b702ac` 读一次，位于 style 9 分支）→ 8/12 不受调性约束。**这修正了 dig-tonality.md §10.3/§11 中「iOS 只有 style 17 有调性门」的结论**：应为 **style 9（因子形式）+ style 17（提前返回形式）**，style 8/12 无。

### 8.3 对 Kotlin 的更新

1. `tonalityGatedStyles` 应为 **{9, 17}**（style 9 用因子乘 0/1，style 17 用提前返回），默认值从 `setOf(17)` 改为 `setOf(9,17)`。
2. 补 `barFactor(beats, targetBars, relationship) = (beats * k / 4) / targetBars`，`k = {0: 0.5, 1: 1.0, 2: 2.0}`，`targetBars` 缺省 8；style 8/12 的 4 因子据此为 `[tempo, vocals, barFactor, loudness]`。
3. relationship 三态来自候选结构偏移 **+0xA9**（`TonalityMap`/区间关系的同族枚举）；Kotlin 侧用 `relationship: Int` 承载即可。

---

## 9. T18：10.0/1.0 base 的策略归属 + relationship 方向

### 9.1 策略目录表（`__AUTH_CONST`，步长 0x90）

10.0/1.0 的四个函数不是 per-style 分派，而是被**策略对象**注入。策略目录表在 `__AUTH_CONST`，每条含：

| 偏移 | 内容 |
|---|---|
| `+0x00` | 构造器 thunk（`pacia` 后把函数指针交给 `0x2c0b66a90 / 0x2c0b66b74`） |
| `+0x08` | 次级函数/元数据指针 |
| `+0x20` | **类型描述符**（`<Name>CandidateGenerationStrategy`） |

实测条目（按地址顺序，名字在 `+0x20`）：

| 条目基址 | 名称 |
|---|---|
| `0x2dd7bfb88` | BeatMatchedHipHopCandidateGenerationStrategy |
| `0x2dd7bfc68` | BeatMatchedPopCandidateGenerationStrategy |
| `0x2dd7bfd48` | DeadAirRemovalCandidateGenerationStrategy |
| `0x2dd7bfdd8` | **FallbackCrossFade**CandidateGenerationStrategy |
| `0x2dd7bfe68` | **SmartCrossFade**CandidateGenerationStrategy |
| `0x2dd7bfef8` | **SoftSkip**CandidateGenerationStrategy |
| `0x2dd7c01e8` | CandidateSelector |

（`BeatMatchedDance*` / `BeatMatchedFilteredCrossFade*` 的类型在 `types.txt` 里有，但不在本段目录内 —— 它们的条目在别的子表/别的段。）

### 9.2 四个函数的归属（地址链，逐步可复核）

| 函数 | base | 注入者（构造器 thunk） | 目录条目 → 名称 | 置信度 |
|---|---|---|---|---|
| `0x2c0b79300` | 1.0 | `0x2c0b672b8`（`0x2c0b672c8 adrp + 0x2c0b672cc add #0x300`） | `0x2dd7bfdd8` +0x20=`0x2dd7bfdf8` → **FallbackCrossFade** | [已证实] |
| `0x2c0b7ad20` | 1.0 | `0x2c0b672e8`（`0x2c0b672f8 adrp + 0x2c0b672fc add #0xd20`） | `0x2dd7bfe68` +0x20=`0x2dd7bfe88` → **SmartCrossFade** | [已证实] |
| `0x2c0b7c764`（策略实现） | — | `0x2c0b67318`（`0x2c0b67328 adrp + 0x2c0b6732c add #0x764`） | `0x2dd7bfef8` +0x20=`0x2dd7bff18` → **SoftSkip** | [已证实] |
| `0x2c0b7f1ec` | 10.0 | 非注入：唯一调用点 `0x2c0b7de08` 在 **SoftSkip 策略实现 `0x2c0b7c764`** 内 | **SoftSkip**（子评分） | [已证实] |
| `0x2c0b82d18` | 10.0 | `0x2c0b67348`（`0x2c0b6736c adrp + 0x2c0b67370 add #0xd18`；同时注入 `0x2c0b80b04`） | 条目 `0x2dd7bff88` **无类型描述符**（后续名字是 `CandidateSelector`）→ **未定** | [未定] |

→ 语义：**1.0 = FallbackCrossFade / SmartCrossFade 的“中性基准”**（这两个策略只用 0.001×overlap + 1.0 常数，即“不区分候选”）；**10.0 = SoftSkip 及其兄弟策略的子评分基准**。它们都不对应任何 style id —— 与 §7.3 的结论一致。

补充：Java/C 都没有这两族常数，因为它们对应的是“非 BM 的兜底策略”，其分数不参与 style 竞争（属于候选生成/兜底链）。

### 9.3 relationship 方向 [待核] → **已解决（不是 bug，是两个不同量）**

iOS 侧：三态字节来自**已解码的候选载荷**（结构偏移 `+0xA9`，171 字节结构；在 `0x2c0b64a24/0x2c0b64a28` 里参与 `Equatable`，全镜像 6 处读取，**没有计算它的代码**）。

Java 侧其实**已经同时存在两个方向**，分属不同量：

| 位置 | 表达式 | 对应量 | 与 iOS 是否一致 |
|---|---|---|---|
| `TahoePlanner27.java:433` `scaledInBars` | `relationship==0 ? inBars/2 : ==2 ? inBars*2 : inBars` | **小节数缩放** | **完全一致**（iOS `0x2c0b70398`/`0x2c0b70368`：0→÷2、2→×2） |
| `TahoeDuration.java:266` | `relationship==0 ? follow/2 : ==2 ? follow*2` | 跟随时长缩放 | **一致** |
| `TahoePlanner27.java:522` `styleTwelveIncoming` | `relationship==0 ? bars*2 : ==2 ? bars/2` | **incoming 区间选取 span** | 方向相反，但**是另一个量** |
| `TahoeDuration.java:218` | `relationship==0 ? span*2 : ==1 ? span : span/2` | 请求 span | 同上，另一个量 |

**结论**：iOS 的 bar 比例因子方向 = Java 的 `scaledInBars`（433 行）方向；Java 在 `styleTwelveIncoming`/`TahoeDuration:218` 用反向只是因为它算的是“区间跨度”而非“缩放因子”。**Java 无需修改**；Kotlin 的 `barFactor` 按 `{0:0.5, 1:1.0, 2:2.0}` 实现即可。

三态枚举候选（`types.txt` 里的 3-case 枚举）：`TempoBinaryScaleFactor{half, one, two}`（`0x2c0bfb988`）与 `TempoBinaryRatio{oneToTwo, oneToOne, twoToOne}`（`0x2c0bfb96c`）。iOS 代码把 0 当“一半”、2 当“两倍”，与 **`TempoBinaryScaleFactor{half,one,two}`** 的命名逐值吻合；`TempoBinaryRatio` 的命名则是比值语义（0=1:2）。两者都可能是 `+0xA9` 的类型，但**从使用方式看更可能是 ScaleFactor**。置信度：中（字段类型未从元数据直接读到）。

### 9.4 对 Kotlin 的最终建议

1. 10.0/1.0 **不进 style base 表**；它们是策略级基准（FallbackCrossFade/SmartCrossFade=1.0、SoftSkip=10.0），只有实现兜底策略链时才需要。
2. `barFactor` 的三态按 `{0:0.5, 1:1.0, 2:2.0}`；Java 的 `scaledInBars` 可作交叉校验代码。
3. 若要 1:1 复现，还需按策略族选择“是否参与 style 竞争”：BM 族的 20/50/20（style 8/9/12）与 Hiphop/Pop/Dance 族（15–20）参与；Fallback/Smart/SoftSkip 属候选兜底链。

---

## 10. T19：style 9 因子 3（`0x2c0b71200`）到底是什么 —— **vocal activity crossing 检查**

### 9.1 调用上下文（`0x2c0b70218`）[证实]

style 9 打分函数 0x2c0b6fe64–0x2c0b705f8 内，因子 3 的构造：

```asm
2c0b6ff40: movi.2d  v11, #0000000000000000   ; d11 = 0.0
2c0b6ff58: fmov     d12, #1.00000000         ; d12 = 1.0
...
2c0b70210: add      x0, x19, #0x1e0
2c0b70214: mov      x1, x25                  ; outgoing song
2c0b70218: mov      x2, x20                  ; incoming song
2c0b7021c: bl       0x2c0b71200             ; -> Bool (w0)
2c0b70220: and      w8, w0, #0xff
2c0b70224: cmp      w8, #0x1
2c0b70228: fcsel    d14, d11, d12, eq        ; true -> 0.0 ; false -> 1.0
```

⇒ **因子 3 = 0.0 当且仅当 0x2c0b71200 返回 true**（此前 §7.2 写反了，已在上文更正）。

### 9.2 `0x2c0b71200` = "Vocal activity relationship" 检查 [证实]

函数 0x2c0b71200–0x2c0b71a48，唯一返回点 0x2c0b718f4（`mov x0,x20`）。四条日志都是**不兼容/坏**的出口：

| 日志 | VA | 出口 |
|---|---|---|
| Vocal activity relationship: Incompatible. Outgoing song structure not available. | 0x2c0c1c5d0（调用 0x2c0b7153c） | 0x2c0b71584 `b 0x2c0b718f0` → `mov w20,#1` → return **1** |
| … Incoming song structure not available. | 0x2c0c1c630（0x2c0b71640） | 同构，return 1 |
| … Outgoing vocal activity map not available. | 0x2c0c1c690（0x2c0b71768） | return 1 |
| … Incoming vocal activity map not available. | 0x2c0c1c6f0（0x2c0b71898） | return 1 |

正常路径（0x2c0b719d4–0x2c0b71a3c）：

```asm
2c0b719d4: mov x0, x21 ; mov x1, x27 ; mov x2, x26
2c0b719e0: bl  0x2c0b72488            ; 出站：结构/区间 -> 逐拍人声强度序列 A
2c0b719f8: mov x0, x22 ; mov x1, x20 ; mov x2, x26
2c0b71a04: bl  0x2c0b72488            ; 入站：序列 B
2c0b71a1c: mov x0, x23 ; mov x1, x21
2c0b71a24: bl  0x2c0b516c8            ; test(A, B) -> Bool
2c0b71a28: mov x20, x0
2c0b71a3c: b   0x2c0b718f4            ; return x20
```

### 9.3 `0x2c0b516c8(A,B)` = 分类重叠/“crossing”判定 [证实]

逐指令对上 And-Mix `TahoeClassificationOverlap.test(outgoing, incoming)`（`And-Mix/stage2/android/src/TahoeClassificationOverlap.java:65-81`）：

```asm
2c0b516f4: ldr x8,[x0,#0x10] ; ldr x9,[x1,#0x10]
2c0b516fc: cmp x9,x8 ; csel x22,x9,x8,lo      ; n = min(lenA, lenB)
...
2c0b517b0: ldrb w10,[x20,x22]                 ; a = A[i]
2c0b517b4: ldrb w11,[x23,x19]                 ; b = B[i]
2c0b517c0: cmp  w10,#0x5
2c0b517c4: ccmp w11,#0x5,#0x4,ne
2c0b517c8: b.eq 0x2c0b51788                   ; 任一方 ==5（无区间/未知哨兵）→ 跳过
2c0b517cc: cmp  w11,w10
2c0b517d0: csel w26,w11,w10,lo                ; min(a,b) 追加进临时数组
...
2c0b51868: bl   0x2c0b80900                   ; 取数组的 maximum（空则 5）
2c0b51870: ands w8,w0,#0xff
2c0b51874: cmp  w8,#0x5 ; cset w8,ne
2c0b5187c: tst  w0,#0xff ; csel w19,wzr,w8,eq   ; 返回 (v != 0 && v != 5)
```

即：`test(A,B) = (max over i of min(A[i],B[i]), i 上 A[i]!=5 且 B[i]!=5) != 0 且 != 5`。
`A[i]/B[i]` 是逐拍（aligned interval）的人声强度字节，**5 = 无 vocal region（空）**（与 dig-stability §7 / §8.2 的 5 哨兵一致）；
所以 **true ⇔ 存在某个对齐拍区间，两边的人声强度都 ≥ 1** —— 也就是“两首歌在同一拍上都在唱”的 **vocal crossing**。

### 9.4 结论与对实现的含义

- `0x2c0b71200` **不是** bar/region 区间相交、也不是 tempo/位置的 crossing；它是 **vocal activity crossing 检查**（出站/入站的逐拍人声强度序列的“同时有人声”判定），
  缺 structure 或 vocalActivityMap 时同样返回 true。
- style 9 因子 3 = `crossing ? 0.0 : 1.0`：**true（有 vocal crossing，或任一端缺 structure/vocalMap）→ 因子 0 → style 9 分数为 0**。
- 这样 iOS 的 6 因子与 C 参考的 `[speed_tag, eligibility, matched_bars>7, crossing, vocals, loudness]` 完全对齐
  （C 的 `crossing = TahoeClassificationOverlap.test(leadActivity, followActivity)`）。
- Kotlin：`factor3 = vocalCrossing(leadSeq, followSeq) ? 0.0 : 1.0`；`vocalCrossing` 按上面 9.3 的 min/max/5 哨兵算法实现；
  缺 structure 或 vocalMap 时按 true 处理（与 iOS 一致）。

