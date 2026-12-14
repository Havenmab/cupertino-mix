# AutoMix / Smart Transitions —— 完整配方

来源：`/System/Library/PrivateFrameworks/_SonicKit_MusicKit.framework/`
（`TransitionStyles.json` 24 条样式 + `DSPGraph.dspg` 信号链），代码符号来自 `SonicKit` / `MediaPlaybackCore` 的 dyld 缓存镜像。

## 1. 信号链（DSPGraph.dspg，graphName SmartTransitions）

```
graphName SmartTransitions

format audioFormat ([sampleRate] [numIns])

in Input
box Gain1 gain 1 1
box Gain2 gain 1 1
box Gain3 gain 1 1
box Gain4 gain 1 1
box AURemixFX ( aufx remx appl ) 1 1
box AUFilter ( aufx filt appl ) 1 1
box AUHipass1 ( aufx hpas appl ) 1 1
box AUHipass2 ( aufx hpas appl ) 1 1
box AULowpass1 ( aufx lpas appl ) 1 1
box AULowpass2 ( aufx lpas appl ) 1 1
box AUDelay ( aufx dely appl ) 1 1
box AUReverb ( aufx rvb2 appl ) 1 1
box Mixer mix 2 1
out Output

wire ( Input 0 ) ( Gain1 0 ) audioFormat
wire ( Gain1 0 ) ( AURemixFX 0 ) audioFormat
wire ( AURemixFX 0 ) ( AUFilter 0 ) audioFormat
wire ( AUFilter 0 ) ( AUHipass1 0 ) audioFormat
wire ( AUHipass1 0 ) ( AULowpass1 0 ) audioFormat
wire ( AULowpass1 0 ) ( Gain2 0 ) audioFormat
wire ( AULowpass1 0 ) ( Gain3 0 ) audioFormat
wire ( Gain2 0 ) ( AUDelay 0 ) audioFormat
wire ( AUDelay 0 ) ( AUReverb 0 ) audioFormat
wire ( AUReverb 0 ) ( AUHipass2 0 ) audioFormat
wire ( AUHipass2 0 ) ( AULowpass2 0 ) audioFormat
wire ( AULowpass2 0 ) ( Gain4 0 ) audioFormat
wire ( Gain3 0 ) ( Mixer 0 ) audioFormat
wire ( Gain4 0 ) ( Mixer 1 ) audioFormat
wire ( Mixer 0 ) ( Output 0 ) audioFormat

param Ga1g 1 in
wireGraphParam Ga1g (Gain1 0 0)

param Ga2g 1 in
wireGraphParam Ga2g (Gain2 0 0)

param Ga3g 1 in
wireGraphParam Ga3g (Gain3 0 0)

param Ga4g 0 in
wireGraphParam Ga4g (Gain4 0 0)

param RXxt 120.0 in
wireGraphParam RXxt (AURemixFX 0 0)

param RXae 0 in
wireGraphParam RXae (AURemixFX 1 0)

param RXaf 1000.0 in
wireGraphParam RXaf (AURemixFX 2 0)

param RXar 0.0 in
wireGraphParam RXar (AURemixFX 3 0)

param RXat 0 in
wireGraphParam RXat (AURemixFX 32 0)

param RXbe 0 in
wireGraphParam RXbe (AURemixFX 4 0)

param RXbf 1000.0 in
wireGraphParam RXbf (AURemixFX 5 0)

param RXbr 0.0 in
wireGraphParam RXbr (AURemixFX 6 0)

param RXbt 0 in
wireGraphParam RXbt (AURemixFX 33 0)

param RXpe 0 in
wireGraphParam RXpe (AURemixFX 7 0)

param RXpr 1 in
wireGraphParam RXpr (AURemixFX 8 0)

param RXpm 1.0 in
wireGraphParam RXpm (AURemixFX 9 0)

param RXve 0 in
wireGraphParam RXve (AURemixFX 10 0)

param RXvt 1.0 in
wireGraphParam RXvt (AURemixFX 11 0)

param RXvs 0.0 in
wireGraphParam RXvs (AURemixFX 12 0)

param RXvd 1.0 in
wireGraphParam RXvd (AURemixFX 36 0)

param RXvw 1.0 in
wireGraphParam RXvw (AURemixFX 37 0)

param RXde 0 in
wireGraphParam RXde (AURemixFX 13 0)

param RXdr 10 in
wireGraphParam RXdr (AURemixFX 14 0)

param RXdf 0.0 in
wireGraphParam RXdf (AURemixFX 15 0)

param RXdg 0.0 in
wireGraphParam RXdg (AURemixFX 16 0)

param RXge 0 in
wireGraphParam RXge (AURemixFX 17 0)

param RXgr 1 in
wireGraphParam RXgr (AURemixFX 18 0)

param RXgd 1.0 in
wireGraphParam RXgd (AURemixFX 19 0)

param RXgw 0.5 in
wireGraphParam RXgw (AURemixFX 20 0)

param RXgg 0.5 in
wireGraphParam RXgg (AURemixFX 21 0)

param RXgf 0.5 in
wireGraphParam RXgf (AURemixFX 22 0)

param RXfe 0 in
wireGraphParam RXfe (AURemixFX 23 0)

param RXfr 1 in
wireGraphParam RXfr (AURemixFX 24 0)

param RXfm 1.0 in
wireGraphParam RXfm (AURemixFX 25 0)

param RXff 0.0 in
wireGraphParam RXff (AURemixFX 26 0)

param RXfd 0.0 in
wireGraphParam RXfd (AURemixFX 34 0)

param RXfc 0.0 in
wireGraphParam RXfc (AURemixFX 35 0)

param RXse 0 in
wireGraphParam RXse (AURemixFX 27 0)

param RXsr 1 in
wireGraphParam RXsr (AURemixFX 28 0)

param RXsf 0.0 in
wireGraphParam RXsf (AURemixFX 29 0)

param RXsm 0.5 in
wireGraphParam RXsm (AURemixFX 30 0)

param RXte 0 in
wireGraphParam RXte (AURemixFX 38 0)

param RXtr 4 in
wireGraphParam RXtr (AURemixFX 39 0)

param RXls 0 in
wireGraphParam RXls (AURemixFX 31 0)

param Fcf1 2500 in
wireGraphParam Fcf1 (AUFilter 3 0)

param Fcg1 0 in   
wireGraphParam Fcg1 (AUFilter 4 0)

param Fbw1 2 in   
wireGraphParam Fbw1 (AUFilter 5 0)

param HP1f 10 in
wireGraphParam HP1f (AUHipass1 0 0)

param HP1r 0 in
wireGraphParam HP1r (AUHipass1 1 0)

param HP2f 10 in
wireGraphParam HP2f (AUHipass2 0 0)

param HP2r 0 in
wireGraphParam HP2r (AUHipass2 1 0)

param LP1f 22000 in
wireGraphParam LP1f (AULowpass1 0 0)

param LP1r 0 in
wireGraphParam LP1r (AULowpass1 1 0)

param LP2f 22000 in
wireGraphParam LP2f (AULowpass2 0 0)

param LP2r 0 in
wireGraphParam LP2r (AULowpass2 1 0)

param DLdw 0 in
wireGraphParam DLdw (AUDelay 0 0)

param DLdt 1 in
wireGraphParam DLdt (AUDelay 1 0)

param DLfb 50 in
wireGraphParam DLfb (AUDelay 2 0)

param DLlf 2500 in
wireGraphParam DLlf (AUDelay 3 0)

param RVdw 0 in
wireGraphParam RVdw (AUReverb 0 0)

param RVga 1 in
wireGraphParam RVga (AUReverb 1 0)

param RVmi 0.008 in
wireGraphParam RVmi (AUReverb 2 0)

param RVma 0.05 in
wireGraphParam RVma (AUReverb 3 0)

param RVlf 1 in
wireGraphParam RVlf (AUReverb 4 0)

param RVhf 0.5 in
wireGraphParam RVhf (AUReverb 5 0)

param RVrr 1 in
wireGraphParam RVrr (AUReverb 6 0)

param bypa 1 in
box BypassProperty property_cast 0 0
wireGraphParam bypa (BypassProperty 0 input)
wireProperty (BypassProperty ui32 output) (AURemixFX 21 global)
wireProperty (BypassProperty ui32 output) (AUFilter 21 global)
wireProperty (BypassProperty ui32 output) (AUHipass1 21 global)
wireProperty (BypassProperty ui32 output) (AUHipass2 21 global)
wireProperty (BypassProperty ui32 output) (AULowpass1 21 global)
wireProperty (BypassProperty ui32 output) (AULowpass2 21 global)
wireProperty (BypassProperty ui32 output) (AUDelay 21 global)
wireProperty (BypassProperty ui32 output) (AUReverb 21 global)
```

## 2. 可被自动化的参数

- `fx_delay_delay_time`  （挂在 AUX_DELAY）
- `fx_delay_dry_wet`  （挂在 AUX_DELAY）
- `fx_delay_feedback`  （挂在 AUX_DELAY）
- `fx_delay_lp_cutoff_frequency`  （挂在 AUX_DELAY）
- `fx_mixer_dry`  （挂在 RECEIVE_MIXER）
- `fx_mixer_wet`  （挂在 RECEIVE_MIXER, SEND_MIXER）
- `fx_reverb_dry_wet`  （挂在 AUX_REVERB）
- `fx_reverb_high_frequency_decay_time`  （挂在 AUX_REVERB）
- `fx_reverb_low_frequency_decay_time`  （挂在 AUX_REVERB）
- `fx_reverb_max_delay_time`  （挂在 AUX_REVERB）
- `fx_reverb_min_delay_time`  （挂在 AUX_REVERB）
- `fx_reverb_randomize_reflections`  （挂在 AUX_REVERB）
- `hp_cutoff_freq`  （挂在 HI_PASS）
- `lp_cutoff_freq`  （挂在 LOW_PASS）
- `lp_reso`  （挂在 LOW_PASS）
- `out_gain`  （挂在 RECEIVE_MIXER）
- `player_gain`  （挂在 INPUT_GAIN）
- `remixfx_beats_per_minute`  （挂在 REMIX_FX）
- `remixfx_filter_a_cutoff`  （挂在 REMIX_FX）
- `remixfx_filter_a_on`  （挂在 REMIX_FX）
- `remixfx_filter_a_resonance`  （挂在 REMIX_FX）
- `remixfx_filter_a_type`  （挂在 REMIX_FX）
- `remixfx_filter_b_cutoff`  （挂在 REMIX_FX）
- `remixfx_filter_b_on`  （挂在 REMIX_FX）
- `remixfx_filter_b_resonance`  （挂在 REMIX_FX）
- `remixfx_filter_b_type`  （挂在 REMIX_FX）
- `remixfx_flanger_center`  （挂在 REMIX_FX）
- `remixfx_flanger_depth`  （挂在 REMIX_FX）
- `remixfx_flanger_feedback`  （挂在 REMIX_FX）
- `remixfx_flanger_mix`  （挂在 REMIX_FX）
- `remixfx_flanger_on`  （挂在 REMIX_FX）
- `remixfx_flanger_rate`  （挂在 REMIX_FX）
- `remixfx_gater_depth`  （挂在 REMIX_FX）
- `remixfx_gater_noise_cutoff`  （挂在 REMIX_FX）
- `remixfx_gater_noise_level`  （挂在 REMIX_FX）
- `remixfx_gater_on`  （挂在 REMIX_FX）
- `remixfx_gater_rate`  （挂在 REMIX_FX）
- `remixfx_lfo_phase_sync`  （挂在 REMIX_FX）
- `remixfx_repeater_mix`  （挂在 REMIX_FX）
- `remixfx_repeater_on`  （挂在 REMIX_FX）
- `remixfx_repeater_rate`  （挂在 REMIX_FX）
- `remixfx_reverb_dry`  （挂在 REMIX_FX）
- `remixfx_reverb_on`  （挂在 REMIX_FX）
- `remixfx_reverb_send`  （挂在 REMIX_FX）
- `remixfx_reverb_time`  （挂在 REMIX_FX）
- `remixfx_reverb_wet`  （挂在 REMIX_FX）
- `send_mixer_gain`  （挂在 SEND_MIXER）
- `ts_rate`  （挂在 TIME_STRETCHING）

插值曲线：`ease-in-0.5`, `ease-in-2`, `ease-in-4`, `ease-out-0.5`, `ease-out-2`, `ease-out-4`, `linear`

## 3. 24 种过渡样式

| id | 名称 | offset | outgoing | incoming |
|---|---|---|---|---|
| 0 | Gapless | rel0+0s | RECEIVE_MIXER @rel1 -0.3s->rel1<br>out_gain 1->0 (ease-in-0.5) | RECEIVE_MIXER @rel0->rel0 +0.3s<br>out_gain 1->1 (ease-out-0.5) |
| 1 | constant-power cross-fade | rel0+0s | RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0 (ease-in-0.5) | RECEIVE_MIXER @rel0->rel1<br>out_gain 0->1 (ease-out-0.5) |
| 2 | constant-power long fade-out short fade-in | rel1-0.3s | RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0 (ease-in-0.5) | RECEIVE_MIXER @rel0.75->rel1<br>out_gain 0->1 (ease-out-0.5) |
| 22 | splice | - | - | - |
| 3 | overlap | - | - | - |
| 33 | overlap + Reverb | - | AUX_REVERB @rel0->rel1<br>fx_reverb_high_frequency_decay_time 0.001->6 (linear)<br>fx_reverb_low_frequency_decay_time 0.001->5 (linear)<br>fx_reverb_min_delay_time 0.008->0.9 (linear)<br>fx_reverb_dry_wet 0->100 (linear)<br>SEND_MIXER @rel0->rel1<br>send_mixer_gain 0->0.75 (linear)<br>RECEIVE_MIXER @rel0->rel1<br>fx_mixer_wet 0->1 (linear) | - |
| 4 | Ease-in Ring-out | rel0+0s | - | RECEIVE_MIXER @rel0->rel0 +2s<br>out_gain 0->1 (ease-out-0.5) |
| 44 | Ease-in Ring-out + Reverb | rel0+0s | AUX_REVERB @rel0->rel1<br>fx_reverb_high_frequency_decay_time 0.001->6 (linear)<br>fx_reverb_low_frequency_decay_time 0.001->5 (linear)<br>fx_reverb_min_delay_time 0.008->0.9 (linear)<br>fx_reverb_dry_wet 0->100 (linear)<br>SEND_MIXER @rel0->rel1<br>send_mixer_gain 0->0.75 (linear)<br>fx_mixer_wet 0->1 (linear) | RECEIVE_MIXER @rel0->rel0 +2s<br>out_gain 0->1 (ease-out-0.5) |
| 5 | BM - Short filter high to low | - | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->200 (ease-out-2)<br>RECEIVE_MIXER @rel1 -0.3s->rel1<br>out_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 20000->10 (ease-out-2)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 1200->20000 (ease-in-4)<br>RECEIVE_MIXER @rel0->rel0 +0.3s<br>out_gain 0->1 (linear) |
| 6 | Beat-matched long fade-out short fade-in - Same Bar num | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->1 (linear)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0 (ease-in-0.5) | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->1 (linear)<br>RECEIVE_MIXER @rel0.75->rel1<br>out_gain 0->1 (ease-out-0.5) |
| 7 | Beat-matched long fade-out dynamic fade-in | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0 (ease-in-0.5) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0->1 (ease-out-0.5) |
| 8 | BM - Filter high to low | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->200 (ease-out-2)<br>RECEIVE_MIXER @rel1 -0.3s->rel1<br>out_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 20000->10 (ease-out-2)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 1200->20000 (ease-in-4)<br>RECEIVE_MIXER @rel0->rel0 +0.3s<br>out_gain 0->1 (linear) |
| 9 | BM - Filter expansion | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->20 (ease-out-2)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 20->200 (ease-out-0.5)<br>RECEIVE_MIXER @rel1 -0.3s->rel1<br>out_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 1000->20000 (ease-out-0.5)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 1000->20 (ease-out-2)<br>RECEIVE_MIXER @rel0->rel0 +0.3s<br>out_gain 0->1 (linear) |
| 10 | BM - Filter long out short in + delay | rel0+0s | TIME_STRETCHING @rel0.75->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->200 (ease-out-2)<br>AUX_DELAY @rel0.75->rel1<br>fx_delay_dry_wet 0->100 (ease-out-2)<br>fx_delay_delay_time {'parameterName': 'beat_length'}->{'parameterName': 'beat_length'} (ease-out-2)<br>SEND_MIXER @rel0.75->rel1<br>send_mixer_gain 0.5->0 (linear)<br>RECEIVE_MIXER @rel0.75->rel1<br>fx_mixer_wet 0->1 (linear)<br>RECEIVE_MIXER @rel1 -0.3s->rel1<br>out_gain 1->0 (linear) | TIME_STRETCHING @rel0.75->rel1<br>ts_rate 2->1 (linear)<br>HI_PASS @rel0.75->rel1<br>hp_cutoff_freq 20000->200 (ease-out-2)<br>RECEIVE_MIXER @rel0.75->rel0.75 +0.3s<br>out_gain 0->1 (linear) |
| 11 | BM - Filter long out short in + Reverb | rel0+0s | TIME_STRETCHING @rel0.5->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->80 (ease-out-2)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 10->200 (ease-in-4)<br>AUX_REVERB @rel0->rel1<br>fx_reverb_high_frequency_decay_time 0.001->4 (linear)<br>fx_reverb_low_frequency_decay_time 0.001->4 (linear)<br>fx_reverb_min_delay_time 0.008->0.052 (linear)<br>fx_reverb_max_delay_time 0.106->0.106 (linear)<br>fx_reverb_randomize_reflections 333->333 (linear)<br>fx_reverb_dry_wet 0->100 (linear)<br>SEND_MIXER @rel0->rel1<br>send_mixer_gain 0->1 (linear) | TIME_STRETCHING @rel0.5->rel1<br>ts_rate 2->1 (linear)<br>LOW_PASS @rel0.5->rel1<br>lp_cutoff_freq 60->21000 (ease-in-4)<br>HI_PASS @rel0.5->rel1<br>hp_cutoff_freq 3000->10 (ease-out-4)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0->1 (linear) |
| 12 | BM - Long filter high to low | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0.25->rel0.75<br>lp_cutoff_freq 20000->200 (ease-out-2)<br>RECEIVE_MIXER @rel0.75 -0.3s->rel0.75<br>out_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>HI_PASS @rel0.25->rel0.75<br>hp_cutoff_freq 20000->10 (ease-out-2)<br>LOW_PASS @rel0.25->rel0.75<br>lp_cutoff_freq 1200->20000 (ease-in-4)<br>RECEIVE_MIXER @rel0.25->rel0.25 +0.3s<br>out_gain 0->1 (linear) |
| 13 | BM - Filter soft + Reverb | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->760 (ease-out-2)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 10->760 (ease-out-0.5)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0.75 (linear)<br>AUX_REVERB @rel0.4->rel0.8<br>fx_reverb_high_frequency_decay_time 0.001->4 (linear)<br>fx_reverb_low_frequency_decay_time 0.001->4 (linear)<br>fx_reverb_min_delay_time 0.008->0.052 (linear)<br>fx_reverb_max_delay_time 0.106->0.106 (linear)<br>fx_reverb_randomize_reflections 333->333 (linear)<br>fx_reverb_dry_wet 0->100 (linear)<br>SEND_MIXER @rel0.4->rel0.8<br>send_mixer_gain 0->1 (linear)<br>RECEIVE_MIXER @rel0.4->rel0.8<br>fx_mixer_wet 0->1 (ease-in-2)<br>fx_mixer_dry 1->0 (ease-in-2)<br>INPUT_GAIN @rel0->rel1<br>player_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 250->250 (ease-out-0.5)<br>lp_cutoff_freq 500->20000 (ease-in-2)<br>lp_reso -5->-5 (ease-in-2)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 150->150 (ease-in-2)<br>hp_cutoff_freq 150->20 (ease-in-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0->0.75 (linear)<br>out_gain 0.75->1 (linear) |
| 14 | No vocal clash one | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->20 (ease-out-2)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 10->300 (ease-out-0.5)<br>AUX_REVERB @rel0.6->rel0.8<br>fx_reverb_high_frequency_decay_time 0.001->0.5 (linear)<br>fx_reverb_low_frequency_decay_time 0.001->1.5 (linear)<br>fx_reverb_min_delay_time 0.008->0.01 (linear)<br>fx_reverb_max_delay_time 0.106->0.03 (linear)<br>fx_reverb_dry_wet 0->100 (linear)<br>SEND_MIXER @rel0.6->rel0.8<br>send_mixer_gain 0->1 (linear)<br>RECEIVE_MIXER @rel0.6->rel0.8<br>fx_mixer_wet 0->1 (ease-in-2)<br>fx_mixer_dry 1->0 (ease-in-2)<br>INPUT_GAIN @rel0->rel1<br>player_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 250->250 (ease-out-0.5)<br>lp_cutoff_freq 500->20000 (ease-in-2)<br>lp_reso -5->-5 (ease-in-2)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 150->150 (ease-in-2)<br>hp_cutoff_freq 150->20 (ease-in-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0->0.75 (linear)<br>out_gain 0.75->1 (linear) |
| 15 | Hiphop - Delay out | - | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>AUX_DELAY @rel0.5->rel0.75<br>fx_delay_dry_wet 0->100 (ease-out-2)<br>fx_delay_delay_time {'parameterName': 'dynamic_beat_length'}->{'parameterName': 'dynamic_beat_length'} (ease-out-2)<br>fx_delay_lp_cutoff_frequency 3000->3000 (linear)<br>fx_delay_feedback 35->35 (linear)<br>SEND_MIXER @rel0.5->rel0.75<br>send_mixer_gain 1->0 (linear)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 20->200 (ease-out-0.5)<br>RECEIVE_MIXER @rel0.5->rel0.5<br>fx_mixer_wet 0->1 (ease-in-2)<br>fx_mixer_dry 1->0 (ease-in-2)<br>RECEIVE_MIXER @rel1 -1s->rel1<br>out_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 200->20000 (ease-in-4)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 300->20 (ease-out-0.5)<br>RECEIVE_MIXER @rel0.375->rel0.375 +1s<br>out_gain 0->1 (linear) |
| 16 | Pop - Delay out | - | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>LOW_PASS @rel0->rel1<br>lp_cutoff_freq 20000->3500 (ease-out-2)<br>AUX_DELAY @rel0->rel1<br>fx_delay_dry_wet 0->100 (ease-out-2)<br>fx_delay_delay_time {'parameterName': 'beat_length'}->{'parameterName': 'beat_length'} (ease-out-2)<br>fx_delay_lp_cutoff_frequency 3500->3500 (linear)<br>fx_delay_feedback 60->60 (linear)<br>SEND_MIXER @rel0->rel1<br>send_mixer_gain 0->0.5 (linear)<br>RECEIVE_MIXER @rel0->rel0<br>fx_mixer_wet 0->1 (ease-in-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0 (linear)<br>INPUT_GAIN @rel0->rel1<br>player_gain 1->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>HI_PASS @rel0->rel1<br>hp_cutoff_freq 5200->20 (ease-out-2)<br>RECEIVE_MIXER @rel0.1875->rel0.375<br>out_gain 0->1 (linear) |
| 17 | Dance - Repeater | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 20->1000 (ease-out-2)<br>remixfx_filter_a_resonance 0->0 (ease-out-2)<br>remixfx_filter_a_type 1->1 (ease-out-2)<br>remixfx_filter_b_on 0->1 (ease-out-2)<br>remixfx_filter_b_cutoff 20000->2111 (ease-out-2)<br>remixfx_filter_b_cutoff 2111->20 (ease-out-2)<br>remixfx_filter_b_resonance 0.3->0.3 (ease-out-2)<br>remixfx_filter_b_type 0->0 (ease-out-2)<br>remixfx_repeater_on 0->1 (ease-out-2)<br>remixfx_repeater_on 1->0 (ease-out-2)<br>remixfx_repeater_rate 1->1 (ease-out-2)<br>remixfx_repeater_rate 2->2 (ease-out-2)<br>remixfx_repeater_rate 3->3 (ease-out-2)<br>remixfx_repeater_rate 4->4 (ease-out-2)<br>remixfx_repeater_rate 5->5 (ease-out-2)<br>remixfx_repeater_mix 1->1 (ease-out-2)<br>remixfx_reverb_on 0->1 (ease-out-2)<br>remixfx_reverb_time 6->6 (ease-out-2)<br>remixfx_reverb_send 0->0.56 (ease-out-2)<br>remixfx_reverb_dry 1->1 (ease-out-2)<br>remixfx_reverb_wet 0.7->0.7 (ease-out-2)<br>remixfx_flanger_on 0->1 (ease-out-2)<br>remixfx_flanger_rate 2->2 (ease-out-2)<br>remixfx_flanger_mix 0->0.45 (ease-out-2)<br>remixfx_flanger_feedback 0.52->0.52 (ease-out-2)<br>remixfx_flanger_depth 0.32->0.32 (ease-out-2)<br>remixfx_flanger_center 0.51->0.51 (ease-out-2)<br>remixfx_lfo_phase_sync 1->1 (ease-out-2) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 1250->950 (ease-out-2)<br>remixfx_filter_a_cutoff 950->200 (ease-out-2)<br>remixfx_filter_a_cutoff 200->20 (ease-out-2)<br>remixfx_filter_a_resonance 0.3->0.3 (ease-out-2)<br>remixfx_filter_a_type 1->1 (ease-out-2)<br>remixfx_filter_b_on 0->1 (ease-out-2)<br>remixfx_filter_b_cutoff 70->1600 (ease-out-2)<br>remixfx_filter_b_cutoff 1600->20000 (ease-out-2)<br>remixfx_filter_b_resonance 0->0 (ease-out-2)<br>remixfx_filter_b_type 0->0 (ease-out-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0->0.4467 (linear)<br>out_gain 0.4467->1 (linear) |
| 18 | Hiphop - Looping | - | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_lfo_phase_sync 0->1 (ease-out-2)<br>remixfx_repeater_on 0->1 (ease-out-2)<br>remixfx_repeater_rate 2->2 (ease-out-2)<br>remixfx_repeater_mix 0->1 (ease-out-2)<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 20000->20 (ease-out-2)<br>remixfx_filter_a_type 0->0 (ease-out-2) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_lfo_phase_sync 0->1 (ease-out-2)<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 2000->20 (ease-out-2)<br>remixfx_filter_a_type 1->1 (ease-out-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0.3162->1 (ease-in-0.5) |
| 19 | Dance - Any Key | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 20->1031 (ease-out-2)<br>remixfx_filter_a_type 1->1 (ease-out-2)<br>remixfx_filter_b_on 0->1 (ease-out-2)<br>remixfx_filter_b_cutoff 20000->2375 (ease-out-2)<br>remixfx_filter_b_cutoff 2375->20 (linear)<br>remixfx_repeater_on 0->1 (ease-out-2)<br>remixfx_repeater_rate 2->2 (ease-out-2)<br>remixfx_reverb_on 0->1 (ease-out-2)<br>remixfx_reverb_time 18->18 (ease-out-2)<br>remixfx_reverb_send 0->1 (ease-out-2)<br>remixfx_reverb_wet 0.815->0.815 (ease-out-2)<br>remixfx_gater_on 0->1 (ease-out-2)<br>remixfx_gater_rate 7->7 (ease-out-2)<br>remixfx_gater_depth 0->1 (ease-out-2)<br>remixfx_gater_noise_level 0->0 (ease-out-2)<br>remixfx_gater_noise_cutoff 0->0 (ease-out-2)<br>remixfx_flanger_on 0->1 (ease-out-2)<br>remixfx_flanger_rate 2->2 (ease-out-2)<br>remixfx_flanger_mix 0->0.63 (ease-out-2)<br>remixfx_flanger_feedback 0.5->0.5 (ease-out-2)<br>remixfx_flanger_depth 0.3->0.3 (ease-out-2)<br>remixfx_flanger_center 0.5->0.5 (ease-out-2)<br>remixfx_lfo_phase_sync 0->1 (ease-out-2) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 1730->20 (ease-out-2)<br>remixfx_filter_a_type 1->1 (ease-out-2)<br>remixfx_filter_b_on 0->1 (ease-out-2)<br>remixfx_filter_b_cutoff 20->20000 (ease-in-4)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0.2239->1 (linear) |
| 20 | Pop - Reverb | rel0+0s | TIME_STRETCHING @rel0->rel1<br>ts_rate 1->2 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 0->1 (ease-out-2)<br>remixfx_filter_a_cutoff 20000->20 (ease-out-4)<br>remixfx_filter_a_resonance 0->0 (ease-out-2)<br>remixfx_filter_a_type 0->0 (ease-out-2)<br>remixfx_filter_b_on 0->1 (ease-out-2)<br>remixfx_filter_b_cutoff 20->600 (linear)<br>remixfx_filter_b_cutoff 600->927 (linear)<br>remixfx_filter_b_resonance 0->0 (ease-out-2)<br>remixfx_filter_b_type 1->1 (ease-out-2)<br>remixfx_reverb_on 0->1 (ease-out-2)<br>remixfx_reverb_time 6->6 (ease-out-2)<br>remixfx_reverb_send 0->1 (linear)<br>remixfx_reverb_dry 1->1 (ease-out-2)<br>remixfx_reverb_wet 0.8->0.8 (ease-out-2)<br>remixfx_lfo_phase_sync 0->1 (ease-out-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 1->0.4217 (linear)<br>out_gain 0.4217->0 (linear) | TIME_STRETCHING @rel0->rel1<br>ts_rate 2->1 (linear)<br>REMIX_FX @rel0->rel1<br>remixfx_beats_per_minute {'parameterName': 'bpm'}->{'parameterName': 'bpm'} (ease-out-2)<br>remixfx_filter_a_on 1->1 (ease-out-2)<br>remixfx_filter_a_cutoff 3300->20 (ease-out-2)<br>remixfx_filter_a_resonance 0->0 (ease-out-2)<br>remixfx_filter_a_type 1->1 (ease-out-2)<br>remixfx_filter_b_on 0->1 (ease-out-2)<br>remixfx_filter_b_cutoff 20->20000 (ease-in-4)<br>remixfx_filter_b_resonance 0->0 (ease-out-2)<br>remixfx_filter_b_type 0->0 (ease-out-2)<br>RECEIVE_MIXER @rel0->rel1<br>out_gain 0->1 (ease-out-2) |

## 4. 门控与降级规则

- TransitionInfo 由 MediaAPI 下发：`[TransitionInfo] Executed MediaAPI network request for transition info - adamID: %s, contentID: %s`，并带 `TransitionInfoStorage` 本地缓存
- 任一端「timing accuracy issues」→ 不允许过渡
- 两端都不是订阅内容 → 降级为 `.fallback`
- 空间音频资产缺 edit list → 降级为 `.crossFadeWithEffects`
- 算法复杂度必须 <= criteria 的 maximum complexity，否则该算法被排除
- 时长不确定按 `Confidence in duration` 分级（High: delta < 阈值；None: delta >= 阈值）

## 5. 调度与时长

- `defaultMaximumTransitionDuration`
- `TransitionSchedulingPolicyStepDuration`
- `alignmentDurationLimitInMilliseconds`
- `ContinuousTransitionScheduler` / `SteppedTransitionScheduler`
- TransitionPlanner 输入 `Criteria` + `Configuration`，输出 `TransitionPlacement` + `TransitionTimeMap`
