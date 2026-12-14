
---

## 11. T13 — TonalityMap 的 start/end 谁写谁读（§10.2 补充）

### 11.1 结论

| 问题 | 结论 | 置信度 |
|---|---|---|
| 谁写 | **反序列化/载荷装配路径**：唯一生产链是 `0x2c0b51da8`（按 field-offset 向量填结构体的“解码器”形状函数），不是打分代码 | [已证实] |
| 谁读 | 打分链只读 `main`（槽位 `Attribute = 1` 硬编码）；**`start`/`end` 在本镜像内没有任何 reader** | [已证实] |
| 跨镜像 | `MediaPlaybackCore` / `SonicKit` / `MusicUnderstanding` 里 `strings | grep -i tonal` **完全为空** | [已证实] |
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
