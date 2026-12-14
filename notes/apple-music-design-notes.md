# Apple Music (iOS) 设计研究手册

> 目标：研究 App 本身的设计，不需要在线内容。
> 结论：**不需要脱壳 IPA**。App Store 下发的包里，资源文件本来就是明文的。

---

## 1. 为什么脱壳是多余的

iOS 的 FairPlay 只加密**主二进制**（Mach-O，`LC_ENCRYPTION_INFO` 里 `cryptid=1`）。
`Assets.car`、`*.lproj`、`Info.plist`、字体、nib/storyboard、颜色集，在 IPA 里**全是明文**。

所以「脱壳」解决的只是「能不能反汇编代码」——那是逆向的事，跟看设计无关。

---

## 2. 合法拿到安装包（你自己的 Apple ID）

```bash
# 安装
brew install ipatool          # 或从 github.com/majd/ipatool/releases 下二进制

# 登录（用你自己的 Apple 账号）
ipatool auth login

# 确认目标：Apple Music / com.apple.Music / id 1108187390 / 免费
ipatool search "apple music" --limit 5

# 免费 App 也要先拿 license，否则 download 会报错
ipatool purchase -b com.apple.Music

# 下载（-o 指定输出目录）
ipatool download -b com.apple.Music -o ~/Downloads

# 想看历史版本（不同大版本的视觉语言差别很大，值得对比）
ipatool list-versions -b com.apple.Music
```

> 备选：macOS 上的 **Apple Configurator 2** 也能把已购 App 导出成 .ipa（图形界面，同样要求是你账号里的已购项）。
> 若系统提示「该 App 为系统内置」，先在设备上删除 Music，再到 App Store 里「获取」一次即可。

---

## 3. 拆包与提取

```bash
unzip -o com.apple.Music_*.ipa -d AM
cd AM/Payload/Music.app

# 1) 资源目录：图片、App 图标、颜色集、矢量 PDF、符号
#    GUI：Asset Catalog Tinkerer (github.com/insidegui/AssetCatalogTinkerer)
#    CLI：acextract (github.com/bartoszj/acextract)
acextract -i Assets.car -o ../out
# 或
AssetCatalogTinkerer   # 直接把 Assets.car 拖进去，可导出全部 + 查看 rendition 元数据

# 2) 元信息 / 版本 / URL scheme / 能力声明
plutil -p Info.plist

# 3) 本地化文案（设计稿里的真实用词、句子长度、截断策略）
ls *.lproj
plutil -convert json -o - en.lproj/Localizable.strings | head -50

# 4) 界面骨架（老式 nib/storyboard 才有；SwiftUI 的没有）
ls Base.lproj/
# ibtool --objects Base.lproj/Main.storyboard   # 需要 Xcode

# 5) 体积与构成
du -sh . ; find . -type f -size +2M | head
```

### 能拿到 / 拿不到

| 想要 | 在包里吗 |
|---|---|
| App 图标（各尺寸）、品牌渐变底图 | ✅ Assets.car |
| 本地 UI 图形（播放器装饰、图标位图） | ✅ 部分 |
| 颜色集（Color Set）→ 真实十六进制 | ✅ |
| 界面文案、多语言、标点与大小写规范 | ✅ *.lproj |
| 界面图标本体 | ⚠️ 多数是 **SF Symbols**（系统字体），包里没有；用 SF Symbols app 按名检索 |
| 编辑推荐图、电台台标、艺人照、专辑封面 | ❌ 服务端 CDN 下发，包里没有 |
| 布局数值、间距、动效曲线 | ❌ 在 SwiftUI 代码 / 编译产物里，只能录屏量 |

> 这就是为什么对 Apple Music 来说，**截图 + 官方组件库**比拆包更有用：它绝大部分「好看」来自系统组件 + 内容取色 + 超大字号，而不是包里那点素材。

---

## 4. 官方资料（比拆包权威）

- **Apple Design Resources** — developer.apple.com/design/resources/
  提供 **iOS 27 / iPadOS 27 UI Kit（Figma / Sketch）**、App Icon Template、生产模板、Icon Composer。这是 Apple 自己给的组件规格，Tab Bar、大标题、工具栏、控制器的真实尺寸都在里面。
- **Human Interface Guidelines** — developer.apple.com/design/human-interface-guidelines/
  重点读 *Tab bars*、*Toolbars*、*Playing audio*、*Lyrics*、*Materials (Liquid Glass)*、*Typography*。
- **SF Symbols** — developer.apple.com/sf-symbols/ （含 SF Pro 字体，官方免费）
- **WWDC 相关 session** — 每次 Apple Music 改版都有设计/实现讲解，比任何逆向资料可靠。

---

## 5. 从官方截图中读出的设计规律

截图：本目录 `shot1.png` ~ `shot6.png`（App Store 原图，1320×2868，即 440×956 pt @3x）。

### 5.1 外壳：双层悬浮胶囊
- 底部 Tab Bar 是**悬浮胶囊**，5 个入口（Home / New / Radio / Library / Search），无顶部分隔线，靠毛玻璃 + 阴影浮起；选中态是一整块浅色胶囊 + 图标文字同时变蓝，不是只换个图标颜色。
- Tab Bar 之上再叠一条**迷你播放器胶囊**（封面缩略 + 标题/艺人 + 暂停 + 下一首），同宽、同圆角语言 → 形成明显「两层」的底部结构。内容滚动时会从这两层后面穿过。

### 5.2 导航与标题
- 不用居中导航标题：**大标题左对齐**，紧贴状态栏，滚动后收缩；Home / Radio 右上角是**圆形头像**入口，二级页换成**圆形玻璃返回** + **圆形省略号**。
- 视觉层级靠字号断层建立，而不是靠分隔线或卡片边框。

### 5.3 横向 shelf 为主的内容节奏
- 卡片 2-up 且有右侧「探头」（peek），把「可横向滑动」写进静态构图。
- 分区标题左对齐加粗 + 右侧 chevron，明确区分「这里只是预览」与「这里能进全量列表」。
- 图片卡的文字压在**底部渐变 scrim** 上，统一三段式：kicker（`Listen Again` / `Made for You` / 全大写 `LISTEN NOW`）+ 主标题 + 次级副标题，字重与字号严格递减。
- **渐变海报卡**（Replay）是唯一允许超大字号 + 高饱和渐变的地方，字大到接近卡宽一半，作为整屏视觉锚点。

### 5.4 播放页：颜色由内容派生
- 全出血封面 + **从封面取色的渐变底** + 白色文字。这是 Apple Music 最有辨识度的规则：强调色不是品牌色，是**当前内容色**。
- 控制区顺序固定：进度条 → 时间/状态标签（`Mixing`、`Sing`）→ 三键传输（前 / 暂停 / 后，明显大于其他控件）→ 音量条 → 三个次级图标（歌词、AirPlay、队列）。
- 歌词态：封面缩成顶部小方块（与标题/艺人同一行），整屏让给歌词；**当前行白色 + 译文次级灰 + 后文渐隐**，用字重与透明度梯度表达时间轴；翻译与伴唱是两个独立的圆形/胶囊开关，浮在歌词两侧。

### 5.5 Playground（AI 生成页）
- 独立全屏 sheet，自带深色渐变底（与主 App 的明亮底形成「模式切换」信号）。
- 顶栏是玻璃质感控件的组合：关闭（圆）、撤销/重做（胶囊）、更多（圆）、**确认（白色实心圆 + 勾）**——主操作不给文字，给形状与填充。
- 正文用「音符图标 + 引号曲目名」呈现 AI 的理由，再接超大标题与统计行（`25 songs, 1 hour 42 minutes`）。
- 底部悬浮 **`Customize playlist?`** 胶囊，把 AI 的下一步建议直接做成可点入口。

### 5.6 可复用的 token（目测，需以 UI Kit 为准）
- 字体：SF Pro Display；标题 Bold/Semibold，正文 Regular；kicker 全大写 + 放宽字距。
- 圆角：同心圆角（外大内小）。封面 4–8pt，内容卡 16–20pt，按钮全圆/胶囊。
- 边距：页面约 20–24pt，卡片间距约 12–16pt，shelf 右侧留 peek 约 24–40pt。
- 颜色：明亮页近纯白 + 单一系统蓝强调；沉浸页全部由封面派生；灰阶承担全部次级信息。

---

## 6. 边界

- 自己研究、学习、做设计分析：可以。
- 分发提取出的素材、把 App 图标 / Apple Music 字标 / 封面图用在自己产品里：侵权 + 违反 Apple 品牌与商标指南。
- 把拆出来的资源打进要上架的 App：会被拒审，且是明确的法律风险。
