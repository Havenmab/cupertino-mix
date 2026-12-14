# dig-tonality.md — TonalityMap、调性关系与 tonalityTag（iOS 27.2.1 / _SonicKit_MusicKit）

> 证据来源：`cache-text/_SonicKit_MusicKit`（从 dyld 缓存 carve 的 __TEXT）+ 原始 dyld 缓存（iOS 27.2.1 根文件系统 `<ios27.2>/private/preboot/Cryptexes/OS/System/Library/Caches/com.apple.dyld/`）。
> 方法学：**数据段（__AUTH_CONST / __DATA）不在 carve 出的 __TEXT 镜像里**，必须直接读原始 subcache；见 §5.1。
> 置信度：**[已证实]** = 指令/字节级；**[高置信]** = 多处独立证据一致；**[推断]** = 由结构/命名推得。

---

## 0. TL;DR

| # | 结论 | 置信度 |
|---|------|--------|
| 1 | `Tonality` = `{ tonic: TonalityTonic, mode: TonalityMode }`；`TonalityTonic` 12 case、`TonalityMode` 3 case（major/minor/**neutral**） | [已证实] |
| 2 | `TonalityMap` **不是**兼容性表，而是**每首歌的分段调性图**：`{ start: Tonality?, main: Tonality, end: Tonality? }`（与 `MelodicnessMap`/`LoudnessMap` 同构） | [已证实] |
| 3 | 关系判定返回 4 值枚举 `identical(0) < similar(1) < compatible(2) < incompatible(3)` | [已证实] |
| 4 | 判定用**两张 12 项静态表**（五度圈顺序），在 `__AUTH_CONST` @ `0x2dd7be920`(minor) / `0x2dd7be958`(major)，字节已导出，与 macOS 26B131 反编译逐元素一致 | [已证实] |
| 5 | 语义：`similar` = **关系大小调**（同五度圈位，如 C 大↔A 小）；`compatible` = **同调式且五度圈相邻**（属/下属调）；**同主音大小调判为 incompatible** | [已证实] |
| 6 | 打分函数 `0x2c0b69f1c` 中 style 17（`cmp x25,#0x11`）乘 **0.0/1.0** 因子，来源是“identical 或 melodicness 不显著” | [已证实] |
| 7 | 第二个兼容函数 `0x2c0b6f76c` 用“不 incompatible 或 melodicness 不显著”，供候选校验/信息存储 | [已证实] |
| 8 | `tonalityTag` > 0 ⇔ 兼容；0 = 任一端缺失；负 = 不兼容（= And-Mix 的 +1/-1） | [高置信] |

**与 And-Mix（macOS 26B131）的逐点对应**：`TahoeTonality.relationship()` ↔ iOS `0x2c0b50d1c`；注释里的 `a3c50/a3d68`（两张表扫描）↔ iOS `0x2c0b50e78`(major)/`0x2c0b50e2c`(minor)；`structuredRelationship()` 的 `b9244` ↔ iOS `0x2c0b6f8bc`（tag byte 检查）。**表内容完全相同**（§5.2）。

---

## 1. 类型元数据（__swift5_types 实测）

脚本：`dig/tonal_meta.py`、`dig/all_enums.py`、`dig/tonalmap_types.py`（Swift field descriptor：字段名在 record+8，类型在 record+4）。

| 类型 | 类型描述符 | field descriptor | 字段 / case |
|---|---|---|---|
| `Tonality` (struct) | `0x2c0bfbbfc` | `0x2c0c05bd4` | `tonic`, `mode` |
| `TonalityMap` (struct) | `0x2c0bfbbe0` | `0x2c0c05ba0` | `start`(Tonality?), `main`(Tonality), `end`(Tonality?) |
| `TonalityMode` (enum) | `0x2c0bfbc18` | `0x2c0c05bfc` | `major`(0), `minor`(1), `neutral`(2) |
| `TonalityTonic` (enum) | `0x2c0bfbc34` | `0x2c0c05c30` | 12 case（见下） |

`TonalityTonic` 声明顺序（= tag 0..11）：

```
0 aFlat  1 a  2 bFlat  3 b  4 c  5 dFlat
6 d      7 eFlat  8 e   9 f  10 gFlat  11 g
```

黑键只写成降号（没有 c#/d#/f#/g#/a# 这些 case）→ 这决定了 KeyModel 35 类往 12 个 tonic 的合并规则（§8）。

`start`/`end` 的类型串带 `Sg`（Optional 糖）后缀，`main` 没有 —— 与 `MelodicnessMap{start?, main, end?}`（fd `0x2c0c05b6c`）完全同构。**[已证实]**

> **重要修正**：第一轮把 `TonalityMap` 当成“兼容性 12×12 表”是错的；它和 `LoudnessMap`/`BeatStabilityMap` 一样，是“主值 + 两端可选”的区间图。

---

## 2. 打包格式（两个独立的 tonality 表示）

从 `0x2c0b6f8bc`（F2 序言）与 `0x2c0b50d3c`（比较函数）逐指令推出：

```asm
2c0b6f8bc: and  x8, x0, #0xff000000     ; 取第 3 字节
2c0b6f8c0: mov  w9, #0x3000000          ; 0x03 << 24
2c0b6f8c4: cmp  x8, x9
2c0b6f8c8: b.ne 2c0b6f9ac               ; != 3 -> 有 tonality
...
2c0b6faec: lsr  x8, x28, #16            ; 取 16-bit 负载
2c0b6faf0: lsr  x1, x0,  #16
2c0b6faf8: bl   2c0b50d1c               ; 关系判定
```

- **线上结构体字段里**：32-bit，`(w >> 16) & 0xffff = tonic | (mode << 8)`，`(w >> 24) & 0xff == 3` 表示 **absent**（Swift `Optional<Tonality>` 的 nil tag 落在 mode 字节上）。
- **比较函数内部**：16-bit `tonic | mode<<8`；mode ∈ {0,1,2}，3 = absent；哨兵值 `0x0300`。**[已证实]**

---

## 3. 关系判定 `0x2c0b50d1c`（核心）

`w0 = tonalityOut (tonic|mode<<8)`, `w1 = tonalityIn` → 返回 `w0 ∈ {0,1,2,3}`。

```asm
2c0b50d3c: and  w8, w1, #0xff00        ; modeIn << 8
2c0b50d40: ubfx w22, w0, #8, #8       ; modeOut
2c0b50d44: cmp  w22, w8, lsr #8       ; mode 相同?
2c0b50d48: b.ne 2c0b50d60
2c0b50d4c: eor  w8, w19, w20
2c0b50d50: and  w8, w8, #0xff         ; tonic 相同?
2c0b50d54: cbnz w8, 2c0b50d60
2c0b50d58: mov  w0, #0x0              ; -> 0 identical
```

之后按 mode 分组（`0x2c0b50d60`..`0x2c0b50dc4`）：同调式(0/0 或 1/1) → `0x2c0b50dc8`；交叉(0/1、1/0) → `0x2c0b50d8c`；任一 mode==2 → 3。

**同调式路径** `0x2c0b50dc8`：
```
i1 = circleIndex(out, mode); i2 = circleIndex(in, mode)
invalid -> 3 ; 相邻(|i1-i2| ∈ {1,11}) -> 2 ; 否则 3
```
**交叉调式路径** `0x2c0b50d8c`：
```asm
2c0b50d90: bl  circleIndex(out); bl ef8      ; ef8 = "cmp(flag,1)"：Z=1 表示该 tonic 不在表里
2c0b50d98: b.eq 0x2c0b50db4                  ; i1 无效 -> db4（混合调式下必落到 3）
2c0b50da8: bl  circleIndex(in);  bl ef8
2c0b50dac: ccmp x21, x0, #0x0, ne            ; 条件不成立(flag2==1)时 flags=0 -> Z=0
2c0b50db0: b.eq 0x2c0b50e24                  ; i1==i2 -> 1(similar)
                                              ; 其余 -> db4 -> 3
```
即：**两端都必须能在表里找到；五度圈位置相同 -> similar(1)，否则 incompatible(3)**（与 macOS 端口 `if (a<0||b<0) return 3` 一致）。

**相邻判定** `0x2c0b50ec0`：
```asm
2c0b50ec0: cmp x1,x0; csel x9=min; csel x8=max
2c0b50ed0: cmp x8, #0xb          ; max==11
           (min==0 && max==11) -> 1    ; 环绕（F <-> C）
2c0b50ee8: cmp x8, x9(=min+1)
2c0b50eec: cset w0, eq                ; max == min+1 -> 1
```
**circleIndex** `0x2c0b50e2c`(minor) / `0x2c0b50e78`(major)：
```asm
2c0b50e2c: ubfx w9, w0, #8, #8     ; mode
2c0b50e34: cbz  w9, 2c0b50e78      ; mode==0 -> 大调表
2c0b50e38: cmp  w9, #2
2c0b50e3c: b.eq 2c0b50eac          ; neutral -> (0, invalid)
2c0b50e48: adrp x9, 0x2dd7be000
2c0b50e4c: add  x9, x9, #0x920     ; 小调表
2c0b50e50: add  x10, x9, x0, lsl #1
2c0b50e54: ldrb w11, [x10]         ; 表[i].tonic
2c0b50e58: ldrb w10, [x10, #1]     ; 表[i].mode
2c0b50e5c: cmp  w11, w8            ; == tonic ?
2c0b50e60: ccmp w10, #1, #0, eq    ; 且 mode==1
2c0b50e64: b.eq 2c0b50eb8          ; found -> (i, valid)
2c0b50e68: add  x0, x0, #1
2c0b50e6c: cmp  x0, #0xc           ; 12 项
2c0b50e70: b.ne 2c0b50e50
```

---

## 4. 枚举 case 名与日志字符串

`__swift5_reflstr` `0x2c0c0a8dc` 起连续 4 个 case 名：`identical`, `similar`, `compatible`, `incompatible`（另有一组 3 值 `identical/compatible/incompatible`，属 `TimeSignatureRelationship` 家族）。
**注意**：这个 4 值枚举不是 Tonality 家族的新类型（Tonality* 只有 4 个类型）；更像通用 `Relationship` / `MusicalCompatibility` 家族（`types.txt:195,225`）。**类型名未确认**（§8）。

日志 ↔ 分支（`__oslogstring` 地址）：

| 地址 | 文本 | 返回 |
|---|---|---|
| `0x2c0c1bd30` | ... False. Outgoing tonality not available. | 0 |
| `0x2c0c1bd80` | ... False. Incoming tonality not available. | 0 |
| `0x2c0c1be90` | ... True. Tonalities identical. | 1 |
| `0x2c0c1be30` | ... True. Tonalities not identical but melodicness insignificant. | 1 |
| `0x2c0c1bdd0` | ... False. Tonalities not identical and melodicness not insignificant. | 0 |
| `0x2c0c1c870` | ... True.（relationship != incompatible） | 1 |
| `0x2c0c1c810` | ... True. Tonalities not compatible but melodicness insignificant. | 1 |
| `0x2c0c1c7b0` | ... False. Tonalities not compatible and melodicness not insignificant. | 0 |

两个消费者：
- **F1** `0x2c0b6a624`：`identical || melodicness insignificant`
- **F2** `0x2c0b6f76c`：`relationship != INCOMPATIBLE || melodicness insignificant`

---

## 5. 静态表（本轮关键取证）

### 5.1 跨 subcache 取数据（方法学）

carve 出的 `cache-text/_SonicKit_MusicKit` 只有 __TEXT 的 fileoff 是对的；`__DATA_CONST/__AUTH_CONST/__AUTH/__DATA` 的 fileoff 在该 subcache 文件里指向别的东西（实测读出来是别的镜像的指令）。正解：**每个 subcache 文件头里有 vaddr→该文件 offset 的 mapping**：

| 文件 | mapping vaddr | 用途 |
|---|---|---|
| `dyld_shared_cache_arm64e.73` | `0x2c0400000` | 本镜像 __TEXT（0x2c0a76000 − 0x2c0400000 = 0x676000 = fileoff ✓） |
| `dyld_shared_cache_arm64e.79.dylddata` | `0x2dcc00000` | 本镜像 __AUTH_CONST |

工具：`python3 dig/cache2.py 0x2dd7be920 48`。

### 5.2 表字节

**minor 表** `0x2dd7be920`（.79.dylddata file offset `0x57b2920`）：
```
0x2dd7be920  01 01 08 01 03 01 0a 01 05 01 00 01 07 01 02 01
0x2dd7be930  09 01 04 01 0b 01 06 01
```
→ `(tonic, mode=1)` 五度圈序：`1,8,3,10,5,0,7,2,9,4,11,6` = **A E B F# C# G# D# A# F C G D**

**major 表** `0x2dd7be958`（file offset `0x57b2958`）：
```
0x2dd7be958  04 00 0b 00 06 00 01 00 08 00 03 00 0a 00 05 00
0x2dd7be968  00 00 07 00 02 00 09 00
```
→ `4,11,6,1,8,3,10,5,0,7,2,9` = **C G D A E B F#(Gb) C#(Db) G#(Ab) D#(Eb) A#(Bb) F**

**与 And-Mix `TahoeTonality.MODE_ZERO/MODE_ONE` 逐元素一致** → iOS 27.2.1 与 macOS 26B131 同算法、同表。**[已证实]**

---

## 6. 两个调用点

| 函数 | 地址 | 语义 | 调用点 | 用途 |
|---|---|---|---|---|
| F1 | `0x2c0b6a624` | identical 或 melodicness 不显著 | `0x2c0b6a348`（函数 `0x2c0b69f1c` 内） | **打分**：style 17 取 0.0/1.0 因子 |
| F2 | `0x2c0b6f76c` | != incompatible 或 melodicness 不显著 | `0x2c0b6f358` | 过渡信息准备/候选校验（bool 写进结构），完整兼容判定 |

### 6.1 style 17 的 0/1 因子（[已证实]）

```asm
2c0b6a018: fmov d11, #1.0                 ; 恒等因子
2c0b6a1f0: cmp  x25, #0x11               ; styleId == 17 ?
2c0b6a1f4: b.eq 2c0b6a310
2c0b6a1f8: cmp  x25, #0x13               ; styleId == 19
2c0b6a1fc: b.ne 2c0b6a524
2c0b6a330: and  w8, w0, #0xff
2c0b6a334: cmp  w8, #0xfb                ; tempoTag <= 251 ?
2c0b6a338: movi.2d v8, #0                 ; d8 = 0.0
2c0b6a33c: fcsel d10, d8, d11, hi         ; tempo 因子 = tag>251 ? 0.0 : 1.0
2c0b6a348: bl   0x2c0b6a624              ; F1
2c0b6a34c: tst  w0, #0x1
2c0b6a350: fcsel d12, d11, d8, ne         ; 调性因子 = 兼容 ? 1.0 : 0.0
```

→ **`tonalityTag>0` 的本质是“乘 0 或乘 1”**，与 tempo 的 `0xfb(251)` 门并列。

> style 9 **不在**这个函数里（全函数只有 `#0x11` 和 `#0x13`）。style 9 的门可能在别处（数据驱动 policy / 或由 F2 的候选校验先行拦截）—— §8 待解。

---

## 7. 关系语义（由表+算法直接推出）

- **identical(0)**：同 tonic + 同 mode
- **similar(1)**：调式不同但**五度圈位置相同** = **关系大小调**（C 大 ↔ A 小、G 大 ↔ E 小 …）
- **compatible(2)**：同调式且五度圈相邻（`|Δ| ∈ {1,11}`）= 属调 / 下属调
- **incompatible(3)**：其余全部，**包括同主音大小调**（C 大 idx0 vs C 小 idx9 → 3）——反直觉，须写进规格
- mode == neutral(2) → 3（除非 identical）

### 7.1 大调×大调 12×12（`dig/matrix.py` 生成）

```
      aFlat a   bFlat b   c   dFlat d   eFlat e   f   gFlat g
aFlat  id  .   .    .   .    cmp  .   cmp  .   .    .    .
a      .   id  .    .   .    .    cmp .    cmp .    .    .
bFlat  .   .   id   .   .    .    .   cmp  .   cmp  .    .
b      .   .   .    id  .    .    .   .    cmp .    cmp  .
c      .   .   .    .   id   .    .   .    .   cmp  .    cmp
dFlat  cmp .   .    .   .    id   .   .    .   .    cmp  .
d      .   cmp .    .   .    .    id  .    .   .    .    cmp
eFlat  cmp .   cmp  .   .    .    .   id   .   .    .    .
e      .   cmp .    cmp .    .    .   .   id   .    .    .
f      .   .   cmp  .   cmp  .    .   .    .   id   .    .
gFlat  .   .   .    cmp .    cmp  .   .    .   .    id   .
g      .   .   .    .   cmp  .    cmp .    .   .    .    id
```
（`id`=identical，`cmp`=compatible，`.`=incompatible；minors 同构，五度圈从 A 起。）

---

## 8. 已知 / 未知

**已证实**：类型结构与 case 顺序（§1）、打包格式（§2）、判定算法与两张表（§3–5）、两个消费者与日志（§4,§6）、style 17 的 0/1 因子（§6.1）。

**高置信**：
- `tonalityTag` 三态（0 / ±1）来自打分因子的 0/1 + “缺失→0”路径；And-Mix 的 +1/-1 是同一事实的另一种编码。
- KeyModel 35 类 → Tonality：`0 = No Key`，`1..17` 大调（含异名重复），`18..34` 小调；合并到 12 tonic 时**降号化**（C#→dFlat, D#→eFlat, F#→gFlat, G#→aFlat, A#→bFlat）。

**未知**：
1. 4 值枚举**类型名**（`Relationship` / `MusicalCompatibility` 待定；reflstr 有 case 名，但 fieldmd 里没匹配到记录，可能在 `__swift5_mpenum` 或别的镜像）。
2. `TonalityMap` 的**消费点**：谁读 `start/main/end`？目前只确认 F1/F2 收的是**单个** `Tonality`（应为 `main`）；分段调性大概率用于跨段校验，代码未定位。
3. style 9 的调性门在哪（§6.1）。
4. `0x2c0b50ef8` 是个"返回 flag、并用最后一条 `cmp` 留 flags"的非常规小函数（`bl` 后紧跟 `b.eq`）；已按 A64 `ccmp` 的"条件不成立则 flags=imm"语义核实：两端都在表里且圈位相同才是 similar，否则 3，与 macOS 端口一致。

---

## 9. 建议默认实现（进 Kotlin 骨架）

```kotlin
enum class Tonic(val tag: Int) {
    A_FLAT(0), A(1), B_FLAT(2), B(3), C(4), D_FLAT(5),
    D(6), E_FLAT(7), E(8), F(9), G_FLAT(10), G(11);
}
enum class Mode(val tag: Int) { MAJOR(0), MINOR(1), NEUTRAL(2) }

object TonalityTables {
    // 0x2dd7be958：24 字节，(tonic, 0) 对
    val MAJOR = intArrayOf(4, 11, 6, 1, 8, 3, 10, 5, 0, 7, 2, 9)
    // 0x2dd7be920：24 字节，(tonic, 1) 对
    val MINOR = intArrayOf(1, 8, 3, 10, 5, 0, 7, 2, 9, 4, 11, 6)
    fun circle(t: Tonic, m: Mode): Int =
        (if (m == Mode.MAJOR) MAJOR else MINOR).indexOf(t.tag)   // -1 = 无效
}

enum class Relationship { IDENTICAL, SIMILAR, COMPATIBLE, INCOMPATIBLE }  // 0..3

fun relationship(a: Tonality, b: Tonality): Relationship {
    if (a.tonic == b.tonic && a.mode == b.mode) return Relationship.IDENTICAL
    if (a.mode == Mode.NEUTRAL || b.mode == Mode.NEUTRAL) return Relationship.INCOMPATIBLE
    val ia = TonalityTables.circle(a.tonic, a.mode)
    val ib = TonalityTables.circle(b.tonic, b.mode)
    if (ia < 0 || ib < 0) return Relationship.INCOMPATIBLE
    if (a.mode != b.mode) return if (ia == ib) Relationship.SIMILAR else Relationship.INCOMPATIBLE
    val d = kotlin.math.abs(ia - ib)
    return if (d == 1 || d == 11) Relationship.COMPATIBLE else Relationship.INCOMPATIBLE
}

// F1 / F2 两个消费者
fun compatibleIdentical(a: Tonality?, b: Tonality?, mel: Boolean): Boolean =
    if (a == null || b == null) false
    else relationship(a, b) == Relationship.IDENTICAL || mel

fun compatible(a: Tonality?, b: Tonality?, mel: Boolean): Boolean =
    if (a == null || b == null) false
    else relationship(a, b) != Relationship.INCOMPATIBLE || mel

// 打分侧：tonalityTag 三态 -> 因子
fun tonalityFactor(styleId: Int, tag: Int): Double =
    if ((styleId == 9 || styleId == 17) && tag <= 0) 0.0 else 1.0
```

**复现脚本**（都在 `dig/`）：`tonal_meta.py`（类型/字段）、`all_enums.py` / `find_compat_enum.py`（枚举列举）、`cache2.py`（跨 subcache 取数据）、`slice_asm.py`（切反汇编）、`find_xref.py`（字符串引用）、`matrix.py`（矩阵）。

---

## 10. 第三轮收尾（T1 / T2 / T3 + tempo 遗留）

### 10.1 T1 — “4 值枚举”的类型名：**它不是一个 4 case 的枚举**

遍历 `__swift5_fieldmd` 中所有指向那 4 个 case 名的相对指针，只找到 **4 个记录位置**，且分成两组、每组 2 条：

| 记录位置（name 指针） | 指向 | 归属类型 |
|---|---|---|
| `0x2c0c05938` | `0x2c0c0a8dc` "identical" | `TempoCompatibility` |
| `0x2c0c05944` | `0x2c0c0a8e6` "similar" | `TempoCompatibility` |
| `0x2c0c05960` | `0x2c0c0a8ee` "compatible" | `TempoRelationship` |
| `0x2c0c0596c` | `0x2c0c0a8f9` "incompatible" | `TempoRelationship` |

结论 **[已证实]**：
- 不存在 `TonalityRelationship` / `TonalityCompatibility` 这类类型；这 4 个字符串是 **两个 2-case 枚举** 的 case 名（`TempoCompatibility{identical, similar}`、`TempoRelationship{compatible, incompatible}`，见 `all_enums.py` 输出）。
- 调性比较函数 `0x2c0b50d1c` 返回的 0..3 **只是一个位序判别值**（调用方只做 `cbz` / `cmp #3` / `and #0xff`），没有对应的具名枚举类型。
- 因此复现时用 `Relationship{IDENTICAL, SIMILAR, COMPATIBLE, INCOMPATIBLE}` 自建枚举是**语义等价**的，不必去找名字。Confidence: 高。

（`__swift5_mpenum` `0x2c0c1f180` 里没有可读的 case 名，不是多负载枚举。）

### 10.2 T2 — `TonalityMap` 的消费点

全镜像里只有 **5 处**“Optional 调性”判定，全部落在 5 个函数：

| 判定形式 | 站点 | 函数 |
|---|---|---|
| `and x0,#0xff000000; cmp #0x3000000`（32-bit 打包形态） | `0x2c0b6a778`, `0x2c0b6a89c` | F1 `0x2c0b6a624` |
| 同上 | `0x2c0b6f8c0`, `0x2c0b6f9e4` | F2 `0x2c0b6f76c` |
| `and w8,#0xff00; cmp #0x300`（16-bit 形态） | `0x2c0b565d8` | **`0x2c0b56470`** |
| 生成 absent：`mov w0,#0x3000000` | `0x2c0b565e0`（与上一行同函数） | 同上 |

- `0x2c0b56470` 是**唯一**把 16-bit 调性转成 F1/F2 用的 32-bit 打包形态（`tonality<<16 | mode<<24`）的地方，也是唯一做 `cmp #0x300` 的地方 → 它是“调性字段的物化点”。返回值的位域拼装（[已证实]）：

```asm
2c0b565d4: and  w8, w23, #0xff00
2c0b565d8: cmp  w8, #0x300            ; 16-bit 调性 absent?
2c0b565dc: b.ne 2c0b565e8
2c0b565e0: mov  w0, #0x3000000        ; -> 32-bit absent 哨兵
...
2c0b566d4: and  x8, x24, #0xffff
2c0b566d8: bfi  x8, x23, #16, #8      ; tonic 落到 bits 16-23
2c0b566dc: orr  x8, x8, x25, lsl #24  ; mode  落到 bits 24-31
2c0b566e4: orr  x0, x8, x9, lsl #32   ; 另一个 16-bit 字段
```
- 该函数通过**泛型/动态成员查找**（`_swift_getTypeByMangledNameInContext` `0x2c0b5bf8c` + witness `0x2c0b5b330` / `0x2c0b5ad74`）访问被分析对象，成功路径把 tonality 放在 bits 16-31 —— 与 F1/F2 的取法（`lsr #16`）**完全吻合**。
- **[高置信]** 因此打分链只消费 **单个**调性（= `TonalityMap.main`）；`start`/`end` 没有出现在任何打分/兼容判定里。
- **[推断]** `start`/`end` 服务于“跨段连续性/报告”（TransitionInfo、诊断日志），而不是分数。若需要，可后续在 `MusicAnalysis` 的导出/日志路径里找；README/诊断里出现过 `leadTonality/followTonality` 这类字段，与“只取 main”自洽。 **（→ 见 §11 T13）**

### 10.3 T3 — style 9 的调性门位置：**代码里没有；它不走调性**

调性兼容只有两个消费者，各只有 **1 个调用者**：
- F1 `0x2c0b6a624` ← `0x2c0b6a348`（函数 `0x2c0b69f1c`）
- F2 `0x2c0b6f76c` ← `0x2c0b6f358`（函数 `0x2c0b6edb0`）

全镜像 style 比较点如下（`cmp xN,#N`）：

| style | 站点 | 函数 | 该函数里是否碰调性 |
|---|---|---|---|
| 17 (0x11) | `0x2c0b6a1f0` | `0x2c0b69f1c` | **是**（F1 → 0/1 因子） |
| 19 (0x13) | `0x2c0b6a1f8` | `0x2c0b69f1c` | 否 |
| 9 | `0x2c0b6fe64` 内 `0x2c0b7017c` → 分支 `0x2c0b701d0` | `0x2c0b6fe64` | **否** |
| 8 | `0x2c0b70174` | `0x2c0b6fe64` | 否 |
| 12 (0xc) | `0x2c0b70184` | `0x2c0b6fe64` | 否 |
| 17 | `0x2c0b66c4c` / `0x2c0b6ccb0` | 其他函数 | 否 |

**style 9 分支 `0x2c0b701d0` 的因子构成**（[已证实]，4 个 double 存进 0x50 字节结果）：

```asm
2c0b701e4: bl 0x2c0b71a4c              ; tempoTag
2c0b701ec: cmp w8,#0xfb; fcsel d10, d11, d12, hi   ; tempo 因子
2c0b70204: bl 0x2c0b70ef8; tst w0,#1; fcsel d13, d12, d11, ne
2c0b7021c: bl 0x2c0b71200; cmp w8,#0x1; fcsel d14, d11, d12, eq
2c0b70238: bl 0x2c0b61474; tst w0,#1; fcsel d15, d9, d12, ne   ; (0.75)
2c0b70254: bl 0x2c0b62090              ; 另一个比例
```
其中 `0x2c0b71200` 是最像“音乐兼容”的一支（返回一个 byte 与 1 比较），但它内部不含 `0x2c0b50d1c` / F1 / F2 调用。

**结论 [高置信]**：iOS 27.2.1 里 **style 9 没有硬编码的“tonalityTag>0”门**。And-Mix（macOS 26B131）里 `styleId==9||17 && tonalityTag<=0 -> 0` 在 iOS 上只对 **style 17** 有对应的汇编（`0x2c0b6a1f0` + F1 + `fcsel d12,1.0,0.0`）。style 9 的调性约束只能是：
(a) 由**候选生成/过滤**阶段统一剔除（F2 那条路径，对所有 style 生效）；或
(b) 来自 `TransitionStyles.json` 的策略数据（不是代码分支）。
复现建议：把 “style 9/17 要求 tonality>0” 实现为**按 style 的常量表**（默认 9 与 17 都开），而不是搜代码。

### 10.4 tempo 遗留：调用者 `0x2c0b707ec` 属 **style 12** 分支

- `0x2c0b705fc` 全镜像**只有一个调用者**：`0x2c0b701a8`，位于 `0x2c0b6fe64` 的分派里 `cmp x8,#8 / #9 / #0xc` 之后的 **style 12 (0xc)** 落空分支（`0x2c0b70184: cmp x8,#0xc; b.ne ...; ...; bl 0x2c0b705fc`）。
- 所以 `0x2c0b707ec` 这段“双阈值 tempo 门”是 **style 12** 的评分分支内部：
```asm
2c0b707ec: ... memcpy(170B) 候选快照
2c0b70804: ldr d0,[0x2c0bee000+0x848]   ; 阈值 A（tight，dig-tempo 的 0.16）
2c0b70814: bl  0x2c0b71a4c              ; -> w26
2c0b70820: ldr d0,[0x2c0bee000+0x8d0]   ; 阈值 B（expanded，0.287）
2c0b70830: bl  0x2c0b71a4c              ; -> w8
2c0b70838: cmp w8,#0xfb
2c0b70840: ccmp w26,#0xfc,#0x0,ls
2c0b7084c: fcsel d8, d10(=0.0), d9(=1.0), lo
```
- 注意：按指令语义，`d8 = 1.0` 只在「expanded 标签 ≤251 **且** tight 标签 ≥252」时成立（`ls` 为假时 `ccmp` 把 flags 置 0，`lo` 成立 → 取 0.0）。这与 dig-tempo 的“tight ≤251 才算兼容”读法**方向相反**，说明该处要么是“宽松通过即可（允许拉伸）”的策略位，要么 tight/expanded 两个阈值寄存器顺序与命名相反。**建议 tempo 侧核对**：这是本轮唯一与既有结论冲突的点，标 [待核]。
- 同一函数里还有 `cmp x22,#9`（`0x2c0b7091c`），`fcsel d1, 50.0, 20.0, eq` → **style 9 在 style-12 分支里只影响一个时长/距离参数（50s vs 20s）**，与调性无关。

### 10.5 对 dig-tonality.md §8 的更新

| §8 项 | 状态 |
|---|---|
| 1. 4 值枚举类型名 | **已解决**：不存在；是 `TempoCompatibility`/`TempoRelationship` 两组 case 名，调性侧用位序值（§10.1） |
| 2. `TonalityMap` 消费点 | **部分解决**：唯一物化点 `0x2c0b56470`（16→32-bit 打包、absent 哨兵）；打分只用 main；start/end 未进打分（§10.2） |
| 3. style 9 调性门 | **已解决（否定）**：代码里没有；建议按 style 常量表实现（§10.3） |
| tempo 调用者归属 | **已解决**：style 12 分支（§10.4） |

**新增脚本**：`dig/scan_style_cmp.py`（style 比较点定位）、`dig/scan_absent16.py`（16-bit absent 判定点）、`dig/t1_enum_owner.py`（case 名→类型归属）、`dig/mpenum.py`。


---

## 11. T13 — TonalityMap 的 start/end 谁写谁读（§10.2 补充）

### 11.1 结论

| 问题 | 结论 | 置信度 |
|---|---|---|
| 谁写 | **反序列化/载荷装配路径**：唯一生产链是 `0x2c0b51da8`（按 field-offset 向量填结构体的“解码器”形状函数），不是打分代码 | [已证实] |
| 谁读 | 打分链只读 `main`（槽位 `Attribute = 1` 硬编码）；**`start`/`end` 在本镜像内没有任何 reader** | [已证实] |
| 跨镜像 | `MediaPlaybackCore` / `SonicKit` / `MusicUnderstanding` 里 `strings -a` 过滤 tonal **完全为空** | [已证实] |
| 性质 | 属于**序列化/分析载荷**类型（Codable 家族），`start`/`end` 是载荷字段 | [高置信] |

即：**`start`/`end` 是“写而不读”的存储字段**（本模块内），保留给载荷/诊断/上层消费者。

### 11.2 生产链（唯一）

物化函数 `0x2c0b56470`（16-bit → 32-bit 打包 + `0x300` absent 判定）**全镜像只有 1 个调用者**：

```asm
2c0b52194: mov  x0, x26
2c0b52198: bl   0x2c0b56470            ; 物化 tonality（内部固定 w1=#1 -> main）
2c0b5219c: mov  x20, x0
2c0b521ac: ldrsw x8, [x27, #0x48]      ; 字段偏移向量
2c0b521b0: add  x8, x22, x8
2c0b521b4: lsr  x9, x20, #32
2c0b521b8: strh w9, [x8, #0x4]
2c0b521bc: str  w20, [x8]              ; 把 tonality 写进记录该字段
```
- 所在函数 **`0x2c0b51da8`–`0x2c0b52428`** 内反复出现 `ldrsw x8,[x27,#0x44/0x48/0x4c]; add x8,x22,x8; str/stp ...`、`memcpy`、`swift_getTypeByMangledNameInContext` 风格调用 —— 这是 **Swift 合成解码器（init(from:) / KeyedDecoding 装配）** 的典型形状，而非评分逻辑 [已证实]。
- 该函数还连续调用 `0x2c0b5b330`（泛型成员访问器）与 `0x2c0b56704`（紧随物化函数的另一个 accessor）→ 一次性填 **多个** 字段（tonality / melodicness / loudness 等）。

### 11.3 为什么可断定 start/end 在本镜像内无人读

1. 全镜像“Optional<Tonality> 缺失判定”只有 5 处：F1×2、F2×2、物化函数里的 `cmp #0x300`（见 §10.2 表）。**没有第二处** `cmp #0x300` / `#0x3000000`，因此不存在“逐个比较 start/main/end”的代码。
2. 物化函数把请求槽位**写死为 1**（= `.main`）：`mov w1,#1` 两次（`0x2c0b56554`、`0x2c0b565f0`）后 `cmp w0,#1` —— 对应 3 槽 `Attribute{start=0, main=1, end=2}` 里的 main；没有调用点传 0 或 2。
3. 三个 map 类型（`TonalityMap`/`MelodicnessMap` 等）在 `__swift5_reflstr` 里紧跟一个嵌套枚举 **`Attribute`**（0x2c0c0aa03 起的 `start/main/end/Attribute` 三连组），说明对外接口是“按属性取槽位”；只有 `.main` 被取用 → `start`/`end` 无消费者。[已证实]
4. 跨模块无消费者（见 11.1 表）。此条为**辅助**证据：Swift 类型引用不需要字符串常量，故权重中等。

### 11.4 为什么判断它是 payload/Codable 类型

- `__swift5_reflstr` 里有一组**键名与字段名不一致**的 CodingKeys 字符串：`beginning`(0x2c0c08e6c) / `ending`(0x2c0c08e76) / `main`(0x2c0c08e7d) / `percentDeviation`(0x2c0c08e90)，而 map 字段名是 `start`/`main`/`end` —— 线上键用 beginning/ending、字段用 start/end，这是**显式 CodingKeys** 的典型特征 [高置信]。对应 3 个 `CodingKeys` 枚举描述符在 `0x2c0bf9bfc` / `0x2c0bf9c20` / `0x2c0bf9cb0`（最后一个带 `percentDeviation`，属 loudness 家族）。
- 字段 `key` 与 `loudnessCurve`、`phrases` 等出现在同一片 reflstr（约 0x2c0c08e50），说明这些 map 属于**“主观属性/分析结果”载荷**。
- 生产链是解码器而非分析器 → map 来自**外部/持久化载荷**，不是本模块现算。

### 11.5 对复现的影响

- 把 `TonalityMap{start?, main, end?}` 建模为**可序列化 DTO**，默认只消费 `main`；`start`/`end` 保留字段并原样透传（编码键名 `beginning/ending/main`）即可，**不要**用它们参与兼容判定。
- 若要“跨段调性连续性”，注意 iOS 没有现成实现可抄 —— 属可选增强，标注为**超出复现范围**。

### 11.6 仍未确认（低优先）

- 三个 `CodingKeys` 与三个 map 的**一一对应**未 100% 钉死：Swift 嵌套类型的 Parent 是 RelativeIndirectablePointer，本轮解析父描述符时偏移链未走通（`dig/t13_parent2.py` 输出异常），只能说“属 map 家族”。置信度：中。
- 镜像外（App/私有框架）是否还有 reader 使用 `start`/`end`：本机只有 4 个 carve 镜像，无法排除；从“载荷类型”定位看，最可能是**持久化/上报**用途。

### 11.7 补充（lead，goal 轮 2）：CodingKeys 的父类型已解出

沿 RelativeIndirectablePointer 的 Anonymous 父链（kind=2 → kind=17/18）走通三组：

```
CodingKeys 0x2c0bf9bfc -> Loudness   (AudioAnalysisAttributes.MediaAPI.Loudness)
CodingKeys 0x2c0bf9c20 -> Key        (AudioAnalysisAttributes.MediaAPI.Key)
CodingKeys 0x2c0bf9cb0 -> Analysis   (AudioAnalysisAttributes.MediaAPI.Analysis)
```

三组 CodingKeys 的 case 与父结构字段同名：

```
Loudness : [beginning, ending, main]
Key      : [beginning, ending, main]
Analysis : [beginning, ending, main, percentDeviation]
```

⇒ 之前说的「显式 CodingKeys（beginning/ending/main）↔ start/main/end」属于 **`AudioAnalysisAttributes.Key`** 这三个载荷类型；`TonalityMap{start,main,end}` 是另一处结构（同一模块内）。这条把 §11.6 的「三组 CodingKeys 一一对应」从『中置信』升为『已解』。

## 12. 更正（lead 整合，来自 dig-scoring.md §8.2 / task-17）

§10.3 的「style 9 在汇编层没有调性门」结论需要更正：

- **style 9 有调性门，但形式是乘法因子**：父函数 `0x2c0b6f358 bl 0x2c0b6f76c`（F2）→ `and w2,w8,#1` → 传给 `0x2c0b6fe64`；打分体内 `0x2c0b6ff3c tst w22,#1; fcsel d0,1.0,0.0,ne; str d0,[x19,#0x30]`，再经 `0x2c0b702ac ldr d0,[x19,#0x30]` 作为 style 9 的 factors[1]。
- **style 17 是提前 `return 0.0`** 的形式（原 §10.2 已证）。
- **style 8 / 12 不受调性约束**（该槽位只被 style 9 读）。
- 因此 Kotlin `tonalityGatedStyles` 默认改回 `{9, 17}`（与 And-Mix Java 一致）。
