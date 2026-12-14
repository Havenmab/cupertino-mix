# DSP 参数映射（dig-dsp）

来源：`/home/ubuntu/ios27.2/System/Library/PrivateFrameworks/_SonicKit_MusicKit.framework/DSPGraph.dspg`（graphName SmartTransitions）+ TransitionStyles.json 的 48 个 parameterId。

## 图结构（复述）

```
Input → Gain1 → AURemixFX → AUFilter → AUHipass1 → AULowpass1
        ├→ Gain2 → AUDelay → AUReverb → AUHipass2 → AULowpass2 → Gain4
        └→ Gain3
        Mixer(Lane0=Gain3, Lane1=Gain4) → Output
```

默认值（.dspg 里写的）：Ga1g=1 Ga2g=1 Ga3g=1 Ga4g=0；LP1f/LP2f=22000；HP1f/HP2f=10；DLdt=1 DLfb=50 DLlf=2500；RVmi=0.008 RVma=0.05 RVlf=1 RVhf=0.5 RVrr=1；RXxt=120。

## 高置信映射（前缀与数量都对得上）

| JSON parameterId | 图中参数 | AU 参数索引 | 默认 | 单位 |
|---|---|---|---|---|
| out_gain | Ga1g | Gain1 | 1 | 0–1 |
| send_mixer_gain | Ga2g | Gain2 | 1 | 0–1 |
| fx_mixer_dry | Ga3g | Gain3 | 1 | 0–1 |
| fx_mixer_wet | Ga4g | Gain4 | 0 | 0–1 |
| lp_cutoff_freq | LP1f（或 LP2f） | Lowpass1 | 22000 | Hz |
| lp_reso | LP1r | Lowpass1 | 0 | 0–1 |
| hp_cutoff_freq | HP1f（或 HP2f） | Hipass1 | 10 | Hz |
| fx_delay_dry_wet | DLdw | Delay | 0 | 0–100 |
| fx_delay_delay_time | DLdt | Delay | 1 | s |
| fx_delay_feedback | DLfb | Delay | 50 | % |
| fx_delay_lp_cutoff_frequency | DLlf | Delay | 2500 | Hz |
| fx_reverb_dry_wet | RVdw | Reverb | 0 | 0–100 |
| fx_reverb_min_delay_time | RVmi | Reverb | 0.008 | s |
| fx_reverb_max_delay_time | RVma | Reverb | 0.05 | s |
| fx_reverb_low_frequency_decay_time | RVlf | Reverb | 1 | s |
| fx_reverb_high_frequency_decay_time | RVhf | Reverb | 0.5 | s |
| fx_reverb_randomize_reflections | RVrr | Reverb | 1 | bool/int |

## remixfx_* → RX*（按语义一一对应）

| parameterId | 图参数 | 索引 | 默认 |
|---|---|---|---|
| remixfx_beats_per_minute | RXxt | 0 | 120.0 |
| remixfx_filter_a_on / cutoff / resonance / type | RXae / RXaf / RXar / RXat | 1 / 2 / 3 / 32 | 0 / 1000 / 0 / 0 |
| remixfx_filter_b_on / cutoff / resonance / type | RXbe / RXbf / RXbr / RXbt | 4 / 5 / 6 / 33 | 0 / 1000 / 0 / 0 |
| remixfx_repeater_on / rate / mix | RXpe / RXpr / RXpm | 7 / 8 / 9 | 0 / 1 / 1.0 |
| remixfx_reverb_on / time / send / wet / dry | RXve / RXvt / RXvs / RXvw / RXvd | 10 / 11 / 12 / 37 / 36 | 0 / 1.0 / 0 / 1.0 / 1.0 |
| remixfx_gater_on / rate / depth | RXge / RXgr / RXgd | 17 / 18 / 19 | 0 / 1 / 1.0 |
| remixfx_flanger_on / rate / mix / feedback / depth / center | RXfe / RXfr / RXfm / RXff / RXfd / RXfc | 23 / 24 / 25 / 26 / 34 / 35 | 0 / 1 / 1.0 / 0 / 0 / 0 |
| remixfx_lfo_phase_sync | RXls | 31 | 0 |

未在样式表里出现的 RX 参数：RXde/RXdr/RXdf/RXdg（remixfx 内部 delay）、RXse/RXsr/RXsf/RXsm、RXte/RXtr、RXgw/RXgg/RXgf（gater 的另三个）——保留在图上，未使用。

## 不确定项

- `out_gain` 到底落 Ga1g 还是别的 gain：按「双 lane 汇聚 + Ga4g 默认 0 是湿声」推断为 Ga1g；LP/HP 的 1/2 号并存（一个在主链、一个在 FX 链），JSON 只有一组合成参数，需实测确认。
- `player_gain`（3 处）不在本图里，可能是外层播放器增益。
- `ts_rate` 不在本图里（时间拉伸由 SonicKit 的 TimeStretch 处理），样式里 1↔2 的倍率应喂给拉伸器而不是本图。
- 单位：rvb2/delay 的 wet/dry 是 0–100 还是 0–1，dspg 未标；按 Apple AU 习惯暂按 0–100（JSON 里 fx_reverb_dry_wet 出现 0→100）。
