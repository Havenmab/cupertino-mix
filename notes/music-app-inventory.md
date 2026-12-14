# Apple Music (iOS 27.2) 结构 / 资源 / 动效 清单

来源：上传的 `Music.app.zip`（94.6 MB，3626 个文件）。

## 0. 二进制体检

| 目标 | 大小 | CPU | 加密 | 本地符号 |
|---|---|---|---|---|
| Music（主） | 23.9 MB | arm64e | 无 LC_ENCRYPTION_INFO | 1（已剥离） |
| Frameworks/MusicApplication | 34 MB | arm64e | 无 | 87,188（未剥离） |

主二进制 import 符号 9,384 个、Swift 段完整（swift5_typeref / reflstr / fieldmd）。

## 1. ObjC 类词表（共 951，其中设计相关 368）

- `CPUINowPlayingViewControllerDataSource`
- `CPUINowPlayingViewControllerDelegate`
- `CarPlayTabBarController`
- `CellConfiguration`
- `ImageGenerationViewControllerDelegate`
- `LyricsAlternativePlatformSupport`
- `LyricsX`
- `LyricsX1`
- `MCDAlbumTracksCell`
- `MCDAlbumTracksTableViewController`
- `MCDAlbumsDetailTableHeaderView`
- `MCDAlbumsTableViewController`
- `MCDArtistsTableViewController`
- `MCDBrowseTableViewController`
- `MCDCompilationsTableViewController`
- `MCDComposersTableViewController`
- `MCDContentItemMusicKitTableViewController`
- `MCDContentItemTableViewController`
- `MCDCuratedPlaylistsTableViewController`
- `MCDForYouGroupTableViewController`
- `MCDForYouTableViewController`
- `MCDFuseTableViewController`
- `MCDGenresViewController`
- `MCDLibraryPinsTableViewController`
- `MCDLibraryTableViewController`
- `MCDMusicNowPlayingViewController`
- `MCDNowPlayingContentManager`
- `MCDNowPlayingContentManagerDelegate`
- `MCDNowPlayingContentManagerProtocol`
- `MCDNowPlayingDataSource`
- `MCDNowPlayingUtils`
- `MCDPlaylistTracksTableViewController`
- `MCDPlaylistsViewController`
- `MCDRadioGenresTableViewController`
- `MCDRadioMusicKitTableViewController`
- `MCDRankedContentCell`
- `MCDRecentlyAddedTableViewController`
- `MCDShuffleActionCell`
- `MCDSiriActionCell`
- `MCDSongsTableViewController`
- `MCDTableView`
- `MCDTableViewCell`
- `MCDTableViewController`
- `MCDTallCell`
- `MCDUpNextViewController`

## 2. 资源名（Assets.car）

主包 3914 条，MusicCore.bundle 2567 条。抽样：

- `0 H3`
- `0 J5`
- `0 JOJ`
- `0 Z`
- `0 oSi`
- `0 qFH`
- `0-dP`
- `0.002`
- `0.36`
- `0.37`
- `0.422 6`
- `0.524`
- `0.63`
- `0.64`
- `0.65 59.4`
- `0.6645L`
- `0.9347L`
- `0/S8p`
- `00.4@`
- `002B`
- `005AI1`
- `006 27.4135`
- `00gP`
- `00pAn`
- `01C6`
- `02.99L`
- `027 57.0316-31.6244C56.2699-32.6719 55`
- `02@P4`
- `02A`
- `02sXV`
- `043C`
- `047C7`
- `04Sc`
- `05 17.087`
- `05 69.2051 64.1333 68`
- `0523C3`
- `052C`
- `0539 35.350`
- `0584C39.575`
- `05F@`

## 3. Core Animation 动效包（MusicCoreUI.bundle/*.caar）

| 包 | 对象数 | 状态 | 动画属性 | 时长样本 |
|---|---|---|---|---|
| BouncyBars.caar | 648 | VariantA, VariantB, VariantC | backgroundColor, bounds, position | 0.091, 0.1818, 0.2727, 0.273, 0.3636, 0.4545, 0.5454, 0.6363 |
| ForwardBackward.caar | 642 | State 1, State 2, State 3, State 4 | backgroundColor, bounds, opacity, path, position, transform | 0.255, 0.3175, 0.8, 0.9975, 1, 2.0 |
| Microphone.caar | 1170 | Off, On Loop | backgroundColor, bounds, opacity, path, position, transform | 0.0873, 0.09, 0.1745, 0.195, 0.25, 0.355, 0.4, 0.49 |
| PlayPauseStop.caar | 472 | - | backgroundColor, bounds, opacity, path, position, transform | 0.3175, 0.8, 0.9, 0.9975, 1, 2.0 |

## 4. AutoMix 专项排查（结论：算法不在包内）

包内 AutoMix 的全部痕迹 —— 都是 UI / 数据 / 上报，没有一处信号处理：

| 位置 | 内容 |
|---|---|
| `en.lproj/Localizable.strings` | 5 条：AutoMix / Mixing / Turn AutoMix On and Off / AutoMix is On / Report AutoMix Feedback |
| `Assets.car` | automix.svg（按钮图标） |
| 符号 `MusicCore.AccessibilityIdentifier.nowPlayingAutoMixButton` | 播放页开关的无障碍标识 |
| 符号 `...nowPlayingSongTransitionsBadgeMixing` / `...BadgeCrossfading` | 过渡状态徽标 |
| 字符串 `nowPlaying.SongTransitionsBadge.{crossfading,blending,trimming,mixing}` | **4 种过渡状态** |
| 字符串 `AutoMixTransitionInformation` / `autoMixTransitionInformation` | 过渡描述的数据类型与字段（与 playActivityFeature 并列，像播放活动/上报载荷） |
| 字符串 `music://automix?outgoing=` | 深链，带 outgoing 参数 |
| 字符串 `╭ AutoMix transition is starting` | 调试日志 |
| 字符串 `Bringing up a TTR prompt for AutoMix transition feedback` | 内部反馈流程（Tap-to-Radar） |
| 符号 `MusicCoreUI.SliderView.transitionSafeStartDownbeat` | 唯一带节拍语义的东西（让滑块避开强拍） |

**缺失的东西更能说明问题**：全包 0 个 bpm、0 个 harmonic，tempo 3 个全无关，beat 11 个里没有节拍跟踪；未链接 CoreML、SoundAnalysis、MediaPlaybackCore。

→ 客户端只负责：开关、状态徽标、过渡信息的接收/上报、反馈入口。混音决策与节拍对齐不在这个二进制里。

## 5. 补充：本地到底有没有「分析」

分两层看，结论不同：

**A. 逐曲特征提取（BPM / 调性 / 节拍网格 / 段落 / 响度）—— 不在本地。**
证据：两个二进制里 `AVAssetReader` `ExtAudioFile` `AVAudioFile` `AVAudioConverter` `AVAssetTrack` 引用数全部为 0。
App 没有任何读取音频文件 PCM 的代码路径，物理上做不到逐曲分析。

**B. 实时频谱 —— 在本地，但只服务可视化。**

| 环节 | 证据 |
|---|---|
| 取数 | `MusicCore.Player.audioAnalyzer: MPCAudioSpectrumObserver?`（MediaPlaybackCore 私有类） |
| 计算 | `Accelerate.vDSP.FFT` + `formWindow(hanningDenormalized)` + `vDSP_ctoz` → FFT → `vDSP_zvmags`（幅度平方） |
| 消费 | `MusicCoreUI.WaveformPlayIndicator`（86 个符号）、`CompositeRenderer.spectrumAnalysis` |

性质：瞬时、只作用于正在播放的音频、不产出可比较的曲目特征。用于封面律动与波形指示器。

**修正**：第 4 节说「未链接 MediaPlaybackCore」——主二进制确实没有，但 `MusicApplication.framework` 链了它。
也就是说**连实时频谱都是系统播放层算好广播出来的**，App 只订阅，从不碰 PCM。

→ 三层分工：服务端出特征与决策 / MediaPlaybackCore 执行与广播 / App 只做 UI 与上报。


