# Genre gate：27.2.1 的流派数据现实与兼容处理（2026-12-17）

这一页记录两件事：
1. `StrategyFamily.matches`（`kotlin/.../planner/StrategyFamily.kt`）在真实 Apple catalog 数据上为什么经常「一个 family 都匹配不上」；
2. 客户端为此做的数据归一化与兜底（以及哪部分是工程偏离、不是原版行为）。

## 1. 数据形状（实测，2026-12-16/17 设备日志）

`AppleMusicAudioAnalysis.genreIds()` 取 `GET /v1/catalog/{sf}/songs/{id}?include=genres` 的
`relationships.genres.data[].id`，得到的是**从具体流派到根流派的链**，**根流派 `34`（"Music"）每个集合里都有**：

| 曲目（样例） | catalog 主流派名 | relationships.genres 的 id 集合 |
|---|---|---|
| 1468058171 / 1193701392 | Pop | `[14, 34]` |
| 1849564442 / 1575659985 | Electronic | `[7, 34]` |
| 1713393675 | House | (含 `17` Dance 的父级链时) `[17, …, 34]` |
| 1439332439 / 1541001553 | Soundtrack | `[16, 34]` |
| 1718856363 / 1689519078 | J-Pop | **只有 `[34]`** |
| 1305659455 / 1305659454 | Anime | **只有 `[34]`** |
| 1713846248 | Pop | `[14, 34]` |
| 1462133705 | （某 Electronic/Pop 混合） | `[14, 34, 7]` |

- `34` 是 genre 树根（iTunes genre tree：`34 -> name="Music"`）；叶子流派的 `genreNames`（`attributes.genreNames`）
  在同一响应里一般是存在的（如 "J-Pop" / "Anime" / "Soundtrack"）。
- 有的 storefront 曲目 `relationships.genres` 只回根 `34`（J-Pop / Anime 等日本曲目实测），没有叶子流派。
  原因未完全确认（推测与 storefront / 曲目在 genre 图里的归属有关）；**不要假设 relationships 一定有具体流派**。
- `FILTERED_ALLOWED` 不含 `16`（Soundtrack），且 `{34}` 不属于任何 family 的 allowed/denied；
  所以 `[16, 34]` 与 `[34]` 在 `StrategyFamily.matches` 下都匹配不到任何 family。

## 2. 现场表现（为什么「几乎所有过渡都回退到 Gapless」）

`StrategyFamily.matches` 卡住后，`AutoMixPlanner.evaluate` 一个 winner 都没有 → `plan()` 返回 null → A1 fallback；
而曲尾/曲头经常是静音（整曲 loudness 曲线），fallback 的 dead-air 判定就选 `FallbackDeadAir → style 0 (Gapless)`，
所以症状是「全部 Gapless」。2026-12-17 日志 10 次 fallback 全部是 `families=[]`（诊断埋在 `cupertino decline:` 行），
**不是**分析解码/缓存/预载问题（同日志 `pair audio` 20/20 侧 `samples=705600 == expected=705600`，`pair analysis` 的
Apple beats/bars/bpm/signals 全部齐全，downbeats ≥ 2）。

## 3. 处理建议（客户端当前做法）

1. **读 genre ids 时去掉根 `34`**（它不代表任何具体风格，也不在 allowed/denied 里）。
2. **关系集合为空/只剩根时，用同一响应的 `attributes.genreNames` 按名字映射回 catalog id**
   （映射表见客户端 `AppleMusicAudioAnalysis` 的 `GENRE_IDS_BY_NAME`：覆盖 `FILTERED_ALLOWED` 的 64 个名字 +
   Soundtrack(16)/House(1048)/Rock(21) 等常见项；J-Pop→27、Anime→29 本来就在 `FILTERED_ALLOWED` 里，映射后
   J-Pop/Anime 对可以正常命中 `BEAT_MATCHED_FILTERED_CROSSFADE`）。
3. **`families=[]` 时做一次无流派门的重试**：只跑 `BEAT_MATCHED_FILTERED_CROSSFADE`（8/9/12，最通用的
   「BM - Filter …」交叉淡），并在日志标 `genre-gate-bypass` / `cupertino plan(ungated filtered): …`。
   这一条是**工程偏离**：原版在流派不匹配时大概率就落到 fallback 层（25G83 的 A1 fallback / dead-air），
   `StrategyFamily` 的 allowed 表是照 And-Mix 记录搬的；是否要在 cupertino-mix 里默认开启，由使用方决定
   （`ReferenceAdapter.plan(..., enableGenreFallback = false)` 可关闭以复现原版兜底）。
4. 若将来拿到更多流派关系证据（如某 storefront 的特例），优先修数据来源而不是扩 allowed 表。

## 4. 与既有文档的关系

- `automix-spec.md` §2 / `StrategyFamily.kt` 的 allowed/denied 集合保持不变（它们是 27.2.1 家族门；
  这批数字是从 And-Mix `TahoePlanner27` 搬来的，ToB 核对时请以 `evidence/` 的静态数据为准）。
- 这里描述的是**数据来源层**的现实；`dig-scoring.md` 里 style 9/17 的 tonality 门、style 8 的 bar 因子不受影响。
- 相关日志行（客户端）：`cupertino decline: planner families=[] outGenres=… inGenres=… …`；
  `cupertino plan(ungated filtered): style=… family=… genres=…`。
