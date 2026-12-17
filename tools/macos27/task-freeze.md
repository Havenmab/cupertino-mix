# Task: Freeze Reverb (`AURemixFX` / `CLiveRemixerFX_FreezeReverb`) — algorithm + RX* semantics

Date: 2026-12-16. Scope: `SonicAudioUnits.framework` in macOS 27.2.1 dyld cache (image VA 0x2ad60e000, subcache `.67`, file offset = VA-0x2a8400000), plus `CLiveRemixerFX_FreezeReverb` / `CPlatinumVerb` / `AURemixFX` AU wrapper.

## TL;DR verdict

1. **The remix reverb is NOT AUReverb2 and NOT a 16-line Hadamard FDN.** It is an in-image `CPlatinumVerb` (Apple's legacy PlatinumVerb-style algorithm): for each stereo pair, a true-stereo early-reflection tap bank (5 taps for the fixed pattern argument 7) → 18 ms history window + predelay, and a mono-summed late tail built from **7 parallel feedback combs (CPVDelay mode 0)** feeding **4 cascaded allpasses (CPVDelay mode 1) per channel**, with 2 CBiquadChain tone filters, an output 250 Hz biquad stage, and a fixed ER/late mix. No noise/seed/prime length generation, no 16×16 Hadamard matrix, no dual low/high-frequency decay times.
2. **RXvt is passed straight through as the reverb time in seconds**, but the internal T60 is **0.99 × RXvt** at the fixed default tone setting (`toneA=99`): comb feedback `g_i = min(1, __exp10f(-3 * delay_i / (Fs * 0.99 * RXvt)))` (clamped to 1). The exponent convention (`pow(10, delay*-3/T)`) is the *same* -60 dB RT60 convention AUReverb2 uses, which is why an AUReverb2 approximation is qualitatively in the right ballpark. There is **no frequency-dependent (0.7×) decay** in the real unit; decay is scalar per comb, and the only HF shaping is a fixed tone filter/250 Hz output filter (no AU parameter for it).
3. **RXvs/RXvd/RXvw** map linearly (0..1) onto: send-gain mixer feeding the reverb, direct/dry-gain mixer, and post-reverb (wet) level. Signal order is `out = fade * (RXvd * in + FXProcess(RXvw) applied to wet(reverb(RXvs * in)))`; `RXvw` enters `CPlatinumVerb` as post-gain **0.36 × RXvw**, and the CPlatinumVerb's own wet mix is `0.54*ER + 0.036*Late` (times 0.36·RXvw). RXve is on/off (activation state with 100 ms send ramp / 10 ms output fade), not a continuous mix.
4. **And-Mix / app approximation:** structure (AUReverb2 16-line FDN) is wrong; `setParams(rxRevTime, rxRevTime*0.7, 100, 0)` adds a 0.7× Nyquist damping that the real reverb does not have. If staying on AUReverb2, the closest decay setting is `lowDecay = highDecay = 0.99*RXvt` (so damping term = 0 → pure scalar T60) and clamp RXvt to the real range **1..200 s** (And-Mix currently clamps 0.2..20 s!). The real ER component, 7-comb/4-allpass density, 18 ms pre-delay and tone filters are missing from the AUReverb2 approximation.

## Evidence: AU parameter table and mapping to FreezeReverb

`AURemixFX::GetParameterInfo` @ 0x2ad653390 reads a 40×32-byte table @ **0x2d8e6fcf8** (CFString name @+0, float min @+8, max @+12, default @+16, clump @+20, unit @+24, flags @+28). Decoded relevant rows:

| id | name | min | max | default | unit | clump |
|---|---|---|---|---|---|---|
| 10 | Reverb On/Off | 0 | 1 | 0 | 2 (Boolean) | 5 |
| 11 | **Reverb Time** | **1** | **200** | **1** | **4 (Seconds)** | 5 |
| 12 | **Reverb Send** | 0 | 1 | 0 | 0 (Generic) | 5 |
| 36 | **Reverb Dry** | 0 | 1 | 1 | 0 | 5 |
| 37 | **Reverb Wet** | 0 | 1 | 1 | 0 | 5 |

(`aep_table.txt` / DSPGraph confirm RXve=id10, RXvt=id11, RXvs=id12, RXvd=id36, RXvw=id37. Note: RXvt is **seconds, 1..200**, not an abstract 1..200 index.)

`AURemixExtensionDSPKernel::setParameter` @ 0x2ad652604 maps AU id via `MapAddress` @ 0x2ad652854 (table 0x2ad659450, 40 qwords): id10→addr37, id11→addr39, id12→addr38, id36→addr40, id37→addr41. Then `CLiveRemixer::Coefficients(addr, value)` @ 0x2ad61f3fc (jump table 0x2ad61fcc4, indexed addr+1) dispatches:
- addr 37 → 0x2ad61f818: calls `CLiveRemixer::Activate(value>0, fx=[this+1888], fx=[this+1840])` @ 0x2ad61fdcc (sets reverb FX active state).
- addr 38 → 0x2ad61fb80 → **`CLiveRemixerFX_FreezeReverb::SetSend(value)`** @ 0x2ad625680 (both FX ptrs [1840]/[1888]).
- addr 39 → 0x2ad61f7d8 → **`SetReverbTime(value)`** @ 0x2ad625664.
- addr 40 → 0x2ad61f500 → **`SetDirectLevel(value)`** @ 0x2ad62571c.
- addr 41 → 0x2ad61f45c → **`SetPostReverbLevel(value)`** @ 0x2ad6256ec.

Note: there is **no AU parameter mapped to `SetTone`**; `SetTone` is called only internally. FreezeReverb ctor sets tone index = 1 (`mov w8,#1; str w8,[x19,#1304]` @ 0x2ad624f1c), so the fixed 'normal' tone tables always apply.

### FreezeReverb state and setters
- Fields: `+1240` send, `+1244` post/wet level, `+1252` off-state time (2.0), `+1256` parameter time, `+1260` active time, `+1264` active state, `+1265` on/off request, `+1266` deactivation pending, `+1304` tone index (default 1). Ctor defaults loaded from 0x2ad655b90 `[0,1,1,2]` and 0x2ad655bb0 `[0,2]`.
- `SetSend(s)` @ 0x2ad625680: stores `[1240]=s`; sets send CMixNtoM (`this+0x240`) level via `SetLevelForInOut(s, ch, ch, ramp)`: ramp 0 on normal set, **100 ms** when activated (`FXActivation` @ 0x2ad625810).
- `SetDirectLevel(d)` @ 0x2ad62571c: clamps 0..1 and sets dry CMixNtoM (`this+0x2e0`) level (linear, 50 ms mixer default ramp).
- `SetPostReverbLevel(w)` @ 0x2ad6256ec: clamps 0..1, stores `[1244]=w`, triggers `SetReverbParameter`.
- `SetReverbTime(t)` @ 0x2ad625664: stores `[1256]=t`; if active (`[1264]==1`) also `[1260]=t`; triggers `SetReverbParameter`.
- `FXActivation(true)`: `[1264]=1`, send ramps to `[1240]` with **100 ms**, `[1260]=[1256]`, recompute coefficients, `SetOutputLevels(1.0)`; `FXActivation(false)`: zero send, `[1260]=[1252]=2.0`, recompute, `SetOutputLevels(0)`. Activation fade time set to **10.0** in ctor (`0x2ad625010`).
- `SetReverbParameter` @ 0x2ad625308: builds a lambda (`ForEach` @ 0x2ad625420 over the per-pair CPlatinumVerb instances) calling `CPlatinumVerb::Coefficients` via vtable slot +0x58 with x1=7 and float args: v0=0.0, v1=100*post, v2=18.0, v3=0.0, v4=20.0, v5=activeTime, v6=100.0, v7=toneA(=99), stack=[400, toneB(=0), 50, toneC(=5000), 0, 100, 100].
- Tone tables (indexed 0/1/2): 0x2e1aa5158 = {120,99,50} (decay-time %), 0x2e1aa5164 = {6,0,-3} (tone band dB), 0x2e1aa5170 = {2000,5000,10000} (tone filter Hz). Default index 1 → 99, 0 dB, 5000 Hz.

### FreezeReverb audio flow (`FXProcess` @ 0x2ad625810)
1. Copies input channels to scratch; send CMixNtoM (`+0x240`, 50 ms ramp) produces `send * input`.
2. `CStereoToMultiChannelBasicFX<CPlatinumVerb>::Process` (`+0x380`, code @ 0x2ad625a20) runs the reverb network on that send signal.
3. Output of reverb passes FreezeReverb's own CBiquadChain at `+0x408` (ctor @ 0x2ad62508c: `SetType(-1,0,10,true)`, `SetFrequency(-1,0,250.0,true)`, `SetQ(-1,0,0.7,-3.0,true)`; type enum not decoded).
4. Dry CMixNtoM (`+0x2e0`) processes original input with level RXvd.
5. `vDSP_vadd` @ 0x2b00a2910 adds reverb output and dry output (both planar). So **dry is added after the reverb/post-wet stage; send feeds only the reverb**.

Because CPlatinumVerb's own direct coefficient is 0 (see below), its output is purely wet; RXvd is applied outside it, RXvw is the CPlatinumVerb post level, RXvs scales what enters the reverb.

## CPlatinumVerb architecture and exact math

Class CPlatinumVerb @ 0x2ad646f6c (ctor), vtable 0x2dc710658. Wrapper `CStereoToMultiChannelBasicFX<CPlatinumVerb>` @ 0x2ad625dd0 creates one instance per independent/mirrored channel pair: `CPlatinumVerb(Fs, 1,1,host)` or `(Fs,2,2,host)`; it also references `-ZTS13CPlatinumVerb` / `CPVDelay`.

### Objects built
- ctor allocates per-pair: 2×7 **CPVDelay** (mode 0, `[+96]=0`, at `+0x300`; 7 ptrs / 56 B per channel) and 2×4 **CPVDelay** (mode 1, `[+96]=1`, at `+0x370`; 4 ptrs / 32 B per channel), each CPVDelay with its own delay buffer.
- 2 `CBiquadChain` filters: `+0x170` (tone filter: SetType 0 for all, SetFrequency(toneC) in Coefficients; default 5000 Hz) and `+0x238` (2 bands at **400 Hz**, band1 gain = 10^(toneB/20) dB; band0/1 type/active set in ctor/Coefficients; default 0 dB). `+0x238` processes the comb sum before the allpass bank (Core branches on flag `[1280] = (toneB==0)`).
- 9 scratch buffers at `+0x128` (each `[this+288]` frames); main history/predelay buffers at `+112/+120/+128` (power-of-two sizes from Fs: `[144]=pow2(0.2*Fs)`, `[152]=pow2(0.237*Fs)`; at 48k both 16384).
- `CPlatinumVerb::Coefficients` @ 0x2ad6479e4; `Core(float*,float*,long,long)` @ 0x2ad6481d4 (mono/independent) and `Core(float*,float*,float*,float*,long)` @ 0x2ad648784 (true stereo); final mix identical in both.

### Early reflections (ER) + pre-delay
- `[944]` ER delay window = `int(18.0 * Fs * 0.001 + 1)` (865 samples @48k; v2=18.0). `[952]` predelay = `max(1, int(arg3*Fs*0.001))` = 1 sample (arg3=0.0).
- ER tap count from table 0x2e1aa54f8 indexed by `(x1-3)` with x1=7 → index 4 → **5 taps** (`[this+1264]=5`); assertions in cstrings `(... > m_lEROffset[0][x])` match.
- Stereo ER synthesis in Coefficients (0x2ad647b40..0x2ad647c50): rowA @ 0x2e1aa53ec = `{1.5,1.6,1.63333,1.8,1.56666}`, rowB @ 0x2e1aa54c8 = `{-2.234,1.0297,2.0594,1.571,1.571}`; `r=rowA[i]`, `cos=cosf(rowB[i])`, `d=sqrt(2500 + 400*r² ± 2000*r*cos)` (stereo sign `2*ch-1`), `delay=int(100*d)` then subtract common min; `gain=0.36/(d/20)²` (stored at `+0x498`). Mono/independent formula uses `delay=int(Fs/17.2*(r-r0))`, `gain=0.8/r²`. (Some path details medium confidence; counts/constants high confidence.)
- Core copies ER taps from circular input history (tap offsets at `+0x3e8`, gains `+0x498`, 64-bit offsets), writes input into history with +`[944]` offset, and computed ER sum into buffer 2 (L) / buffer 3 (R).
- Predelay/late input: history is delayed by `[944]` window and `[952]` predelay, then a 2-tap `[1,1]` sum into buffer 4 (mono late input). In true stereo the two channel histories are summed first (`+120` and `+128` added @ 0x2ad648b64).

### Late reverb: 7 parallel combs + 4 allpasses (per pair; allpass stereo, comb bank effectively mono)
- 7 comb delays (group 1, mode 0, `+0x300`): delay_i = `int(s8 * 40.0 * (Fs/344.0) * T[i])` where `s8 = stack4/50.0 + 0.1 = 0.1` (stack4=0.0), T @ 0x2e1aa5520 = `{1.0, 1.45, 1.2193, 1.711, 1.8521, 1.3531, 1.109}` → i.e. `delay_i = int(Fs * T[i] / 86)` (at 48k: 558, 809, 680, 955, 1033, 755, 619 samples; sum ≈ 112 ms).
- Comb feedback: `g_i = min(1.0, __exp10f(-3.0 * delay_i / (Fs * time * toneA/100)))` (0x2ad647f68..0x2ad647f84; 0x2b0095dc0 resolves to `___exp10f` in libsystem_m). `time * toneA/100` is built as `s12 * (arg7*0.01)`: `[sp+148]=time*0.99` (default tone index 1). Thus **RT60 = 0.99 × RXvt seconds**, single scalar decay, no frequency dependence.
- CPVDelay mode 0 process (0x2ad649170): `delayed = buf[(write)|mask]`; `buf[(write+delay)&mask] = (1-g²)*in + g*delayed`; output = `delayed` (+ previous output if `[52]` impose=1; first comb has impose 0, others 1 → sum of 7 combs).
- 4 allpass delays (group 2, mode 1, `+0x370`): delay_i = `int(0.31 * Fs * T2[ch][i])` with `s8*3.1 = 0.31`; T2 @ 0x2e1aa553c: ch0 `{0.001,0.00585,0.0197,0.0093}`, ch1 `{0.00101,0.00595,0.01901,0.00925}` (≈15/87/293/138 samples @48k); allpass coefficient `g = clamp(100 * 0.007) = 0.7` for all 4; mode 1 sets buffer write `(1-g²)*in + g*delayed`, output `delayed - g*old_output` (classic allpass; old output buffer preloaded with input), so cascaded 4× Schroeder allpass diffusers per channel.
- `Coefficients` also sets `[1272]=7` and delay/feedback parameters, and builds tone filters.

### Final CPlatinumVerb mix
`Core` final loop (0x2ad648688 for Core1, 0x2ad648de0 for Core2):
`out[ch] = [964]*in[ch] + [960] * ( [988]*3.0 * ER[ch] + [984]*0.2 * Late[ch] )` (+ tiny 1e-10).
From Coefficients: `[984]=50*0.01=0.5`, `[988]=0.5` (fixed), `[960]=postLevel * 0.36`, `[964]=0` (arg0*0.01). Therefore:
**CPlatinumVerb wet output = RXvw * 0.36 * (1.5*ER + 0.1*Late) = RXvw * (0.54*ER + 0.036*Late)**, where `postLevel=clamp(RXvw,0,1)` from FreezeReverb, and ER/Late are the signals above. `[960]`/`[964]` have an internal ramp mechanism (`[968]/[972]` current values, `[976]/[980]` step sizes) used when coefficients change.

## Comparison to And-Mix `reverb_stereo.c` / app `AutoMixReverb2` (fidelity verdict)

**Shape/parameter semantics (OK):** AU IDs, units, ranges/defaults; linear send × input, dry × input, wet level; RXvt controls RT60 linearly; reverb off/on gates the wet path. Decay convention `10^(-3*delay/(Fs*T60))` matches AUReverb2's formula, so T60 scaling is right.

**Algorithm (not faithful):**
- Real: ER tap bank (5 taps, 18 ms window) + 18 ms/predelay history + **7 parallel combs** + **4 allpasses/channel** + fixed tone filters (5 kHz, 400 Hz band) + 250 Hz output filter; late tail comb bank is mono-fed, stereo only via allpasses; no random/prime lengths, no Hadamard FDN, no `min/max delay 0.008..0.05`. AUReverb2: 16 prime-jittered FDN rings with 16×16 Hadamard, `0.008..0.05 s`, stereo excitation, normalized wet sum, 1-sample projection. Completely different impulse response/density.
- Decay: real has **one scalar T60 = 0.99*RXvt** (default tone); no separate high-frequency decay. AUReverb2 approximation sets `(time, 0.7*time)` which adds damping (history gain) not present in real unit; to mimic decay convention in AUReverb2 use `lowDecay=highDecay=0.99*RXvt` (damping=0).
- Real fixed tone filters color the spectrum (default 5 kHz/400 Hz/0 dB; plus 250 Hz stage) — not modelled by AUReverb2 use.
- Wet gain: real includes 0.36 post scale and ER/late weights 1.5/0.1, and ER taps have geometric gains; AUReverb2 normalizes wet energy differently. Only relative RXvw scaling is likely right, absolute level differs.
- **Range bug in And-Mix:** `TahoeDsp27.java` clamps `remixfx_reverb_time` to `0.2..20.0` (line 328), while the real AU range is **1..200 seconds** (default 1); also app `AutoMixEffects.ensureReverb` uses `highDecay = low * 0.7` and presumably min clamp; should use 1..200 s and scalar decay.
- Send/order approximation `l = l*dry + outL*wet` with `processSample(l*send, r*send)` matches the real block order qualitatively (`send → reverb → post/wet → + dry*in`), but in the real unit send/level are smoothed mixers (50 ms ramp) and RXve activation ramps send 100 ms + output fade 10 ms.

## Tape Delay (`RXde/RXdr/RXdf/RXdg`) — confirmed
AU IDs: 13 Delay On/Off, 14 Delay Rate (0..23, default 10, Indexed), 15 Delay Feedback (0..1, default 0), 16 Delay Level (0..1, default 0). MapAddress: 13→28, 14→31, 15→29, 16→30.
- id13/addr28 → handler 0x2ad61f7c4: `CLiveRemixerFX::Activate(value>0)` @ 0x2ad620884 on TapeDelay object (`[this+1816]`).
- id14/addr31 → handler 0x2ad61f620 → **`CLiveRemixerFX_TapeDelay::SetRate`** @ 0x2ad62c36c, with the value first mapped by `setParameter` lookup table @ **0x2d8e6f578** (index×16+8) to: `{1, 4/3, 3/2, 2, 8/3, 3, 4, 16/3, 6, 8, 32/3, 12, 16, 64/3, 24, 32, 128/3, 48, 64, 256/3, 96, 128, 512/3, 192}`. Default index 10 → **12.0**. `SetRate` clamps to ≥1, stores `[784]`. `SetWholeNoteDuration(dur)` @ 0x2ad62c380 computes `delayPeriod = dur / rate` (`[788]`) and calls `SetDelayParameter`; so delay time = whole-note duration / mapped rate.
- id15/addr29 → `SetFeedback` @ 0x2ad62c25c: stores raw 0..1 at `[792]`; `[780]=70*fb`; updates internal delay modulation (`0x2ad650e38`).
- id16/addr30 → `SetMix` @ 0x2ad62c430: stores raw 0..1 at `[768]`, then `SetDelayParameter` passes `mix*100` (percent) to internal delay. So RXdg is wet/dry mix (0..1), not a pure send.

## Filter A/B (`RXae/RXaf/RXar/RXat`, `RXbe/RXbf/RXbr/RXbt`) — partial
IDs: A on/off=1, cutoff=2 (20..20000 Hz, default 1000), resonance=3 (0..1 default 0), type=32 (0..2 default 0); B same at IDs 4,5,6,33. MapAddress id1..3→addr0..3, id4..6→addr4..6, id32→addr3, id33→addr7. Handlers dispatch to Filter A object `[this+1768]`, Filter B `[this+1776]`: On/Off→`CLiveRemixerFX::Activate`; Cutoff→`CLiveRemixerFX_Filter::SetCutoff` @ 0x2ad623e70; Resonance→`SetResonance` @ 0x2ad6222c0; Type→`SetType` @ 0x2ad624104 (`[this+940]`).
- **Cutoff normalization (confirmed):** `Filter::SetCutoff` computes `t = (1/3) * log10f(clamp(cutoff,20,20000)/20)` (log10 stub 0x2b0097b20 = `_log10f`; double 1/3 @ 0x2ad655b50), with cutoff<20 forced to 0; stores `[936]=t` (0..1 log-frequency; 1000 Hz→0.566, 20 Hz→0, 20 kHz→1) and calls `Filter::Calc` @ 0x2ad623ef0.
- **Type semantics (decoded from Calc):** Filter contains per-channel **two CStateVarTV state-variable filters** (ctor @ 0x2ad64e090, modes 0 and 1, QMode=1) plus a CMixNtoM (`+0x180`) selecting between raw input / filter0 / filter1. Type 0 selects one filter, Type 1 selects the other, Type 2 is **auto**: `w = (t >= 0.5)` (threshold ≈ 632 Hz) and cutoff is remapped to the selected band (`2t` or `2t−1`). Cutoff/resonance reach the filters as smoothed control signals (two CSource @ +0x220/+0x290 for cutoff half-bands, +0x300 for resonance; 50 ms smoothing; wired as CStateVarTV modulation inputs @ 0x2ad6238dc..0x2ad623a70).
- **Resonance/Q formula not fully resolved:** `SetResonance(r)` only calls `CSource::SetValue(+0x300, r, false)` (0x2ad64d3f0) → smoothed 0..1 control feeding CStateVarTV modulation; `CStateVarTV::SetQ` is not called after construction, so Q is derived inside CStateVarTV's modulation processing (QMode=1). Exact Q-vs-r curve would require decoding CStateVarTV::Process (`0x2ad64e598`) / CalcMode (`0x2ad64e04c`) — not completed.
- Note ctor initial CStateVarTV cutoff calls use channel index * 0.01 (0.0 / 0.01) — likely per-channel cutoff offset, not user cutoff.

## Confidence / uncertainties
- **High:** AU param IDs/ranges/defaults and RX* mapping (tables + jump table + handlers disassembled); Reverb Time passed as seconds; FreezeReverb uses CPlatinumVerb; CPlatinumVerb = ER bank + 7 CPVDelay comb bank (mode0) + 4 CPVDelay allpass bank (mode1) + CBiquadChain tone/output filters; decay formula `g=min(1,exp10f(-3*delay/(Fs*0.99*RXvt)))`; final wet mix `RXvw*0.36*(1.5*ER+0.1*Late)`; send/dry/wet order; Tape Delay mapping and rate table.
- **Medium:** exact ER stereo delay/gain formula constants; exact buffer wiring of the 7-comb bank vs two allpass chains (mono late input sum then L/R allpasses appears from Core2; a couple of buffer indices are quirky, e.g. group2 first input buffer6 for both channels, likely mono late bus); the 250 Hz output filter type (CBiquadChain type=10, freq 250, SetQ(0.7,-3.0)) not identified as HP/LP; ER tap tables for x1=7 used in stereo branch.
- **Low/unresolved:** Filter resonance/Q curve and CStateVarTV internal cutoff mapping; exact CBiquadChain type enum; whether the 7-comb bank is truly identical for L/R (looks mono-fed) vs one set selected by tone flags `[1280]/[1281]`; exact `SetTone` trigger (no AU param; fixed default 1).

## Key addresses (for follow-up)
- AU param table 0x2d8e6fcf8; MapAddress table 0x2ad659450; setParameter 0x2ad652604; GetParameterInfo 0x2ad653390.
- CLiveRemixer::Coefficients 0x2ad61f3fc, jump table 0x2ad61fcc4; FreezeReverb setters 0x2ad625680/0x2ad625664/0x2ad6256ec/0x2ad62571c/0x2ad625794; FXProcess 0x2ad625810; SetReverbParameter 0x2ad625308.
- CPlatinumVerb ctor 0x2ad646f6c; Coefficients 0x2ad6479e4; Core1 0x2ad6481d4; Core2 0x2ad648784; CPVDelay Process 0x2ad649170; vtable 0x2dc710658 (Coefficients slot +0x58).
- Data: tone/ER/late tables 0x2e1aa5158..0x2e1aa5540; constants 0x2ad655ae8(0.01), 0x2ad655bd0(0.7), 0x2ad655b4c(20000), 0x2ad658c2c(0.1), 0x2ad658c30(3.1), 0x2ad658c34(0.007); log10f stub 0x2b0097b20, exp10f stub 0x2b0095dc0.