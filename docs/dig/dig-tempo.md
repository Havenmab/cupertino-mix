# dig-tempo：0.16 / 0.287 的度量定义（结论）

状态：**已定论**（2026-12-14，iOS 27.2.1 dyld 缓存 + And-Mix 25G83/26B131 交叉验证）
对象：`_SonicKit_MusicKit` 中 tempo 兼容闸门，常量 0.16（紧）/ 0.287（扩展）。

---

## 0. 一句话结论

阈值作用在 **自然对数域** 上：

```
dist = | ln(BPM_lead) − ln(BPM_follow · 2^k) |,  k ∈ {0,1,2}（乘数 0.5 / 1 / 2 中取使 dist 最小者）
compatible  ⇔  dist ≤ 0.16（紧） 或  ≤ 0.287（扩展）
```

即 **|ln(a/b)|（先做八度折叠，再取自然对数差的绝对值）**，**不是** |a/b−1|，**也不是** |log2(a/b)|。
同时确认了返回 tag 的编码：`0xFC` 唯一表示不兼容；兼容 = `0x80|k`（需要拉伸，k=0/1/2）或精确相等时的裸 `k`（0/1/2）。

置信度：**高**（每条都有指令/常量/独立实现三重证据，见下）。

---

## 1. 调用链（已证实，地址均来自 /tmp/ma.asm，_SonicKit_MusicKit __TEXT 基址 0x2c0a76000）

```
调用者 0x2c0b707ec 附近：
2c0b707ec: add  x25, x19, #0x1a8
2c0b707f0: add  x0, x19, #0x1a8
2c0b707f4: add  x1, x19, #0xb8
2c0b707f8: mov  w2, #0xaa            ; 170 字节
2c0b707fc: bl   0x2c80d5170          ; memmove(dst=self+0x1a8, src=self+0xb8, 170)  ← 复制一份 tempo 分析快照
2c0b70800: adrp x8, 0x2c0bee000
2c0b70804: ldr  d0, [x8, #0x848]     ; = 0.16
2c0b70808: add  x0, x19, #0x1a8
2c0b7080c: mov  x1, x20
2c0b70810: mov  x2, x22
2c0b70814: bl   0x2c0b71a4c          ; tight  tag → w26
2c0b70818: and  w26, w0, #0xff
2c0b7081c: adrp x8, 0x2c0bee000
2c0b70820: ldr  d0, [x8, #0x8d0]     ; = 0.287
2c0b70824: add  x0, x19, #0x1a8
2c0b70828: mov  x1, x20
2c0b7082c: mov  x2, x22
2c0b70830: bl   0x2c0b71a4c          ; expanded tag → w8
2c0b70834: and  w8, w0, #0xff
2c0b70838: cmp  w8, #0xfb            ; expanded ≤ 0xfb ?
2c0b7083c: mov  w8, #0xfc
2c0b70840: ccmp w26, w8, #0x0, ls    ; 且 tight < 0xfc ?
```

常量页（__const，file offset 表见下）里 0.16 与 0.287 周围就是 tempo 常量簇，佐证这是 tempo 路径：

| vaddr | 值 | 说明（推断） |
|---|---|---|
| 0x2c0bee800 | 0.5 | TempoBinaryScaleFactor.half |
| 0x2c0bee808 | 1.0 | .one |
| 0x2c0bee810 | 2.0 | .two |
| 0x2c0bee818 | 90.0 | tempo 范围下界之一 |
| 0x2c0bee848 | **0.16** | 紧阈值（bit 0x3fc47ae147ae147b） |
| 0x2c0bee850 | 75.0 | 有效 tempo 下限（oslog 有 "Valid tempo range"） |
| 0x2c0bee858 | 300.0 | 有效 tempo 上限 |
| 0x2c0bee8d0 | **0.287** | 扩展阈值（bit 0x3fd25e353f7ced91） |

---

## 2. 真正的比较函数：0x2c0b47118（已证实）

wrapper 0x2c0b71a4c 入口 `mov.16b v8, v0` 保存阈值后，在 0x2c0b71d8c 用 `mov.16b v0, v8` 把阈值转发给 0x2c0b47118：

```
2c0b71d7c: mov x0, x20 ; mov x1, x21       ; 输入 A = (Double 位模式, 标志)
2c0b71d84: mov x2, x22 ; mov x3, x24       ; 输入 B = (Double 位模式, 标志)
2c0b71d8c: mov.16b v0, v8                  ; 阈值 0.16 / 0.287
2c0b71d90: bl  0x2c0b47118
```

（输入 A/B 由 0x2c0b44460 从两份分析结果取出，返回 x0=Double 位模式、x1=标志字节。标志就是 `Tempo.representation`：0=beatsPerMinute，1=beatDuration，见 §4 的 reflstr。）

0x2c0b47118 逻辑（逐条已核对）：

```
2c0b4714c: bl   0x2c0b4747c          ; w0 = 最优八度关系 k（0/1/2）
2c0b47150: mov  x19, x0
2c0b47154: mov  x1, x23 ; mov x2, x22
2c0b4715c: bl   0x2c0b47788          ; 用 k 把 B 缩放为 B'（0.5/1/2，按 period 标志决定乘或除）
2c0b47160: mov  x22, x0 ; mov x23, x1 ; B' = (x22, w23)
2c0b47168: mov  x2, x20 ; mov x3, x21
2c0b47170: bl   0x2c0b477dc          ; 精确相等？(单位感知)
2c0b47174: tbnz w0, #0, 0x2c0b471cc  ; 相等 → 直接返回裸 k（0/1/2）
2c0b47178: and  w8, w23, #0xff       ; B' 的 period 标志
2c0b4717c: fmov d0, x22              ; B' 的值
2c0b47180: mov  x9, #0x404e000000000000
2c0b47184: fmov d10, x9              ; d10 = 60.0
2c0b47188: fdiv d1, d10, d0          ; 60 / B'
2c0b4718c: cmp  w8, #0x1
2c0b47190: fcsel d0, d1, d0, eq      ; 若 representation==beatDuration → 转 BPM
2c0b47194: bl   0x2c80d50e0          ; f(BPM_B') —— 自然对数，见 §3
2c0b47198: mov.16b v9, v0
2c0b4719c: and  w8, w21, #0xff
2c0b471a0: fmov d0, x20
2c0b471a4: fdiv d1, d10, d0
2c0b471a8: cmp  w8, #0x1
2c0b471ac: fcsel d0, d1, d0, eq
2c0b471b0: bl   0x2c80d50e0          ; f(BPM_A)
2c0b471b4: fabd d0, d9, d0           ; |ln(A) − ln(B')|
2c0b471b8: fcmp d0, d8               ; 与阈值比较
2c0b471bc: b.ls 0x2c0b471c8          ; dist <= 阈值 → 兼容
2c0b471c0: mov  w19, #0xfc           ; 否则 0xFC（incompatible）
2c0b471c4: b    0x2c0b471cc
2c0b471c8: orr  w19, w19, #0xffffff80 ; 兼容：0x80 | k  → 低字节 0x80/0x81/0x82
2c0b471cc: mov  x0, x19              ; 返回（调用方 and w0,#0xff）
```

要点：
- 两个输入都先归一到 **BPM**（`Tempo.representation == beatDuration` 时做 `60/x`；标志位 0/1 直接来自 Tempo 类型，见 §4）；
- 对 **B** 做八度缩放（0.5/1/2）后再比，缩放因子 k 由 0x2c0b4747c 选出（使对数距离最小）；
- 对 **A** 不做缩放；距离 = `|ln(A_bpm) − ln(B'_bpm)|`。

### 2.1 八度关系选择函数 0x2c0b4747c

```
2c0b474ec: ldrb w25, [x12, x28]      ; 表 0x2dd7bd000+0xf48 的 3 个字节
                                       ; 实读 dyld_shared_cache_arm64e.79.dylddata off 0x57b1f48 = 00 01 02
2c0b474f0: cbz  w25, 0x2c0b4750c     ; 0 → d0 = 0.5
2c0b474fc: cmp  w25, #0x1
2c0b47500: b.eq 0x2c0b47538          ; 1 → 恒等
2c0b47504: fmov d0, #2.0             ; 2 → 2.0
2c0b4750c: fmov d0, #0.5
2c0b47510: and  w8, w10, #0xff       ; period 标志
2c0b47514: cmp  w8, #0x1
2c0b4751c: fdiv d0, d8, d0           ; period==1: period / factor
2c0b47530: fmul d0, d0, d8           ; 否则: factor * value
...
2c0b47680: bl   0x2c80d50e0          ; ln(candidate_bpm)
2c0b476c8: fabd d0, d9, d8           ; |ln(candidate) − ln(lead)|
... 三选一，取最小距离对应的表字节 tag（w19）
2c0b47758: 返回 tag（0/1/2）
```

`0x2c0b47788` 是同一乘数的"施加"版本：`w0=0→0.5`、`1→恒等`、`else→2.0`，再按 period 标志做 `value/factor` 或 `factor*value`。`0x2c0b477dc` 是精确相等判定（仅在单位不同时把 period 一侧 `60/x` 后比较，回 `cset eq`）。

---

## 3. f = 自然对数（已证实，直接来自 iOS 27.2.1 缓存）

0x2c80d50e0 不在 _SonicKit_MusicKit 里，而是 dyld 缓存的 **branch island**：
- 地址落在 `dyld_shared_cache_arm64e.74`（mapping vmaddr 0x2c80d0000，size 0x38000，fileoff 0），文件偏移 0x50e0：
  ```
  2c80d50e0: adrp x16, #0x2624000    ; 0x90013130
  2c80d50e4: add  x16, x16, #0x9c0   ; 0x91270210
  2c80d50e8: br   x16                ; 0xd61f0200
  ```
  → 目标 `0x2ca6f99c0`（`adrp base = 0x2c80d5000`）。
- 0x2ca6f99c0 属于 **/usr/lib/system/libsystem_m.dylib**（cache-index：base 0x2ca6f4000，size 0x3d8e8，shard .75）。
- 反汇编（从 shard .75 文件偏移 0x22F9DC0 读 0x600 字节，llvm-mc -triple=arm64e）：

```
2ca6f99c0: pacibsp
2ca6f99c4: stp  x29, x30, [sp, #-16]!
2ca6f99cc: fmov x0, d0                ; 按位处理 double
2ca6f99d0: mov  x1, #0x10000000000000 ; 2^-1022? 等哨兵比较（log 的入参检查）
...
2ca6f99e8: adrp x1, #0x29000
2ca6f99ec: add  x1, x1, #0xb10        ; 系数表 0x2ca72ab10
2ca6f99f0: ld1  {v16.1d..v19.1d}, [x1], #32
...
2ca6f9a0c: ... fmadd/fmul 多项式
2ca6f9a40: cbz  x3, ...
2ca6f9a48: ldr  d2, [x1]
2ca6f9a4c: adr  x1, #212
2ca6f9a50: scvtf d0, x3               ; 指数转 double
2ca6f9a54: ldp  d6, d7, [x1]          ; = 0.6931471526622772, 2.7897668087737545e-08
2ca6f9a58: fmadd d2, d0, d7, d2       ; + e * ln2_lo
2ca6f9a5c: fmadd d3, d0, d6, d3       ; + e * ln2_hi
2ca6f9a60: fadd d2, d2, d4
2ca6f9a64: fadd d1, d1, d2
2ca6f9a68: fadd d0, d3, d1
2ca6f9a6c: ldp x29, x30, [sp], #16
2ca6f9a70: retab
```

判定为自然对数的直接证据（libsystem_m.dylib 内该函数的字面量池，vaddr 0x2ca6f9b28）：
- `0x2ca6f9b28 = 0.6931471526622772`（ln2 高段）
- `0x2ca6f9b30 = 2.7897668087737545e-08`（ln2 低段；二者相加 = 0.6931471805599453 = ln 2 精确到双精度）
- 指数项直接是 `e * ln2_hi/lo`，函数末尾没有 ×1.4427（log2）或 ×0.4343（log10）的缩放 → **返回 ln，不是 log2/log10**。
- 系数表 0x2ca72ab10 是 `1/(2k+1)` 级数表（1/389, 1/390, …, 1/400=0.0025 …），与 ln 的 atanh 级数一致。

佐证（其他调用点）：模块内 15 处 `bl 0x2c80d50e0`，其余在时间拉伸速率映射（如 0x2c0b9d48c：`(log(y2)-log(y1))/d10`）、0x2c0bc94e4、0x2c0bce910 的指数/速率插值中——这些位置本来就用自然对数，说明该地址确实是 libm `log`。

**结论：阈值单位 = 自然对数单位（nats），对应倍率**

| 阈值 | |ln ratio| ≤ t 等价倍率 | 置信度 |
|---|---|---|
| 0.16（紧） | ratio ∈ [0.85214, 1.17351]（≈ ±17.4%） | 高 |
| 0.287（扩展） | ratio ∈ [0.75051, 1.33242]（≈ −25% / +33.2%） | 高 |

> 对照：若按 |ratio−1|，0.16 应为 [0.84,1.16]；若按 |log2|，0.16 应为 [0.895,1.117]。实测倍率区间是 0.852–1.174，只能是 ln。

---

## 4. tag 编码与 0.5 / 1 / 2 的来源（已证实）

编码由 0x2c0b47118 的两个出口与 0x2c0b4747c 共同确定：

| 低字节 | 含义 | 出处 |
|---|---|---|
| `0x00/0x01/0x02` | 精确相等（单位归一后）；裸关系 k（half/same/double） | 0x2c0b47174 `tbnz` → 0x2c0b471cc 直接返回 x19 |
| `0x80/0x81/0x82` | 在阈值内兼容（需拉伸）；`0x80 | k` | 0x2c0b471c8 `orr w19,w19,#0xffffff80` |
| `0xFC` | 不兼容 | 0x2c0b471c0 `mov w19,#0xfc` |

- 所以调用方 `cmp w8,#0xfb` 是精确边界：**0xFC 是唯一的不兼容值**（0x80..0x82 与 0x00..0x02 均 ≤0xFB）；0x83..0xFB 在本函数中不产生，0xFD..0xFF 未观察到。与 And-Mix 枚举一致：`AM_APPLE_TEMPO_HALF=0, SAME=1, DOUBLE=2, STRETCHED=128, INCOMPATIBLE=252`（apple_schedule.h:83-87）。
- k 的值 = 使 |ln(lead) − ln(follow·2^k)| 最小的乘数序号，0→0.5、1→1.0、2→2.0（0x2c0b47788 和 0x2c0b4747c 的 `fmul/fdiv` 分支）。
- 0x80 位（STRETCHED）= "需要变速/拉伸"：精确相等走裸 tag（不拉伸），阈值内但不等走 `0x80|k`（需拉伸），超阈值走 0xFC。
- 枚举名对应（推断，来自 reflstr 顺序）：`TempoBinaryScaleFactor { half, one, two }`（_SonicKit_MusicKit.reflstr.txt:711-713）↔ 0.5/1.0/2.0；`TempoBinaryRatio { oneToTwo, oneToOne, twoToOne }`（:708-710）↔ k=0/1/2 的关系语义；`Tempo.representation { beatsPerMinute, beatDuration }`（:721-722）↔ 输入标志 0/1。

---

## 5. And-Mix 交叉验证（独立实现，macOS 25G83/26B131）

- `And-Mix/stage2/apple-schedule/tempo_relationship.c:539-572` 的 `tempo_relationship()` 与 iOS 反汇编**逐句同构**：
  - `multipliers[] = {0.5, 1.0, 2.0}`；`lead_is_period ? 60.0/lead : lead`；`natural_log`；
  - 三选一取最小 `fabs(natural_log(bpm) - lead_log)`；相等路径返回 `best`；
  - `best_distance <= (expanded ? 0.287 : 0.16) ? best | AM_APPLE_TEMPO_STRETCHED : AM_APPLE_TEMPO_INCOMPATIBLE`（0x80 / 0xFC）。
- 测试 `Core27Check.java:938-941`：`tempoCompatibilityRelationship(107.0, 131.0, expanded=1)` 必须兼容。
  - ln(131/107)=0.202368 ≤ 0.287 → 兼容；
  - log2(131/107)=0.291956 > 0.287 → 会不兼容。**该用例直接排除 log2**，支持 ln。
- `TahoePlanner27.java:340` 注释"tight 0.16 (~17%) gate"与 e^0.16=1.1735 的 +17.35% 吻合。
- `TahoeBeatRecipeScoring.java:27`："...BPM and the expanded 0.287 threshold, never the pre-scale BPM"——与 iOS 里"先按最优 k 缩放 follow，再拿 0.287 比"一致；0.16 用于 before、0.287 用于 after（Style 12）。

---

## 6. 对 Kotlin 实现的直接公式（可直接落地的伪代码）

```kotlin
// Representation: 0=BPM, 1=beatDuration(秒/拍)
fun bpm(value: Double, isPeriod: Boolean) = if (isPeriod) 60.0 / value else value

fun tempoRelationship(leadV: Double, leadPeriod: Boolean,
                      followV: Double, followPeriod: Boolean,
                      expanded: Boolean): Int {
    val leadBpm = bpm(leadV, leadPeriod)
    val followBpm = bpm(followV, followPeriod)
    if (!(leadBpm > 0.0) || !(followBpm > 0.0)) return 0xFC
    val mult = doubleArrayOf(0.5, 1.0, 2.0)
    var best = 0; var bestDist = Double.MAX_VALUE
    for (k in 0..2) {
        val d = abs(ln(followBpm * mult[k]) - ln(leadBpm))
        if (k == 0 || d < bestDist) { best = k; bestDist = d }
    }
    // 精确相等（单位感知；实际等价于比较归一后的 BPM）
    val eq = if (leadPeriod && followPeriod) leadV == followV
             else if (!leadPeriod && !followPeriod) leadV == followV
             else leadBpm == followBpm
    if (eq) return best                       // 裸 0/1/2
    return if (bestDist <= (if (expanded) 0.287 else 0.16)) best or 0x80 else 0xFC
}
fun compatible(tag: Int) = (tag and 0xFF) <= 0xFB
```

注意：0.16/0.287 是 **ln 空间** 阈值。若实现里用 log2/log10，需要换算（0.16/ln2=0.23083 oct，0.287/ln2=0.41405 oct），否则边界会错。

---

## 7. 推断与残余不确定（标注）

| 项 | 结论 | 置信度 |
|---|---|---|
| 阈值作用于自然对数差 | 已证实（指令 + libm 常量 + And-Mix 测试） | 高 |
| 八度折叠 k 取 min（0.5/1/2） | 已证实（0x2c0b4747c 循环 + 取 min） | 高 |
| tag = 0x80|k / 0xFC | 已证实（0x2c0b471c0/c8） | 高 |
| 0x80 = "需拉伸" | 强烈推断（精确相等不带 0x80，And-Mix 命名 STRETCHED） | 中高 |
| 0.287 是否刻意取 ln(4/3)=0.287682 | 仅数值近似（差 0.24%）；常量字面量就是 0.287，不排除另取 1.3324 | 低 |
| 0.16/0.287 的具体业务含义 | 0.16≈±17% 紧、0.287≈−25%/+33% 扩展；是否等于 1.22^(±?) 未定 | 低 |
| 常量 75/300 为有效 BPM 上下界 | 邻近同页 + oslog "Valid tempo range" 推断 | 中 |
| 0x2c0b707ec 调用者属于哪个 style 分支 | 未核（0x2c0b70838 处 fcsel 是 0/1 权重，需继续跟） | — |

---

## 8. 复现/审计命令（可在本机重跑）

```bash
# 1) 重建反汇编（若 /tmp/ma.asm 丢失）
llvm-objdump -d --no-show-raw-insn cache-text/_SonicKit_MusicKit > /tmp/ma.asm
# 2) 关键函数区间
sed -n '212387,212440p' /tmp/ma.asm     # 0x2c0b47118 阈值比较
sed -n '212604,212798p' /tmp/ma.asm     # 0x2c0b4747c 八度选择
sed -n '212799,212840p' /tmp/ma.asm     # 0x2c0b47788 / 0x2c0b477dc
sed -n '255984,256200p' /tmp/ma.asm     # wrapper 0x2c0b71a4c
# 3) 缓存 island → libsystem_m
#   shard .74 @ fileoff 0x50e0: adrp x16,#0x2624000; add x16,x16,#0x9c0; br x16 → 0x2ca6f99c0
#   shard .75 @ vaddr 0x2ca6f99c0: ln2 hi/lo @ 0x2ca6f9b28 / 0x2ca6f9b30
# 4) And-Mix 对照
sed -n '539,572p' And-Mix/stage2/apple-schedule/tempo_relationship.c
sed -n '937,941p' And-Mix/stage2/android/test/Core27Check.java
```

关键 vaddr：过阈值调用点 `0x2c0b70814`/`0x2c0b70830`；阈值常量 `0x2c0bee848`/`0x2c0bee8d0`；比较函数 `0x2c0b47118`；八度选择 `0x2c0b4747c`；缩放 `0x2c0b47788`；相等判定 `0x2c0b477dc`；ln 的 island `0x2c80d50e0` → libsystem_m `0x2ca6f99c0`。

## 后续核对（第三轮，lead 追加）

tonality-digger 在 style 12 分支定位到同一组阈值调用（`0x2c0b70820-0x2c0b7084c`），并注意到 `fcsel` 方向与本文「tight ≤0xfb 才兼容」看似相反。按指令逐条展开：

```
2c0b70838: cmp  w8, #0xfb          ; w8 = expanded(0.287) tag
2c0b7083c: mov  w8, #0xfc
2c0b70840: ccmp w26, w8, #0x0, ls  ; expanded compat 时比较 tight(0.16) 与 0xfc，否则 flags=0
2c0b7084c: fcsel d8, d10(0), d9(1), lo
```

结果：`d8 = 1.0 ⇔ expanded 兼容 且 tight 不兼容`（tight tag == 0xFC）。因此该位是「仅靠扩展阈值才兼容」的标志（相当于需要拉伸），不是兼容布尔，**不推翻**本文的 tight/expanded 判定。

另：调用者 `0x2c0b707ec` 确认属 **style 12** 分支（`0x2c0b6fe64` 的 `cmp x8,#0xc` 路径）。
