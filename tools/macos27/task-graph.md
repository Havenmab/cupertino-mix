# Task: SmartTransitions DSP graph driver, pre/post time-stretch, and automation -> AU path

Scope: macOS 27.2.1 (26B131) dyld shared cache, `_SonicKit_MusicKit`, AVFCore/AVFoundation, AudioDSPGraph, SonicAudioUnits.
Timeboxed investigation; confidence levels are stated per claim. **Bottom line: the SmartTransitions graph is instantiated/driven through AVFoundation's `AVAudioMixProcessingEffect` / `AVAudioMixInputParameters` / `AVAudioMix` (built in `_SonicKit_MusicKit`, implemented in AVFCore), not through a graph owned by SonicKit/MusicKit. The graph itself has no time-stretch node; time-stretch is a separate mechanism (`ts_rate` scheduling -> `speedRampMappings: [CMTimeMapping]` / `TimeStretchingSchedule`). Whether AVFoundation runs the processing-effect DSP before or after the time-pitch stage was not proven by disassembly; best structural inference is that it runs in the player-item/track audio-mix stage on the presentation timeline (i.e. after time mapping/time-stretch), which would put AURemixFX time constants in output/transition seconds.**

## 1. Where the graph comes from (HIGH confidence)

All in `_SonicKit_MusicKit` VA 0x2b5db7000 (subcache .69; `__text` 0x2b5db8c38..0x2b5f1ef1c; exports = VA 0x2b5db7000 + export addr):

- `Transition.DSPGraph` is a RawRepresentable<String> wrapper whose raw value is the **dspg text itself**; `.default` (getter at 0x2b5efddbc) loads the bundle resource:
  ```
  2b5efddc8  mov x0,#0x5344; movk x0,#0x4750,lsl#16; movk x0,#0x6172,lsl#32; movk x0,#0x6870,lsl#48  ; "DSPGraph"
  2b5efddd8  mov x1,#0xe800000000000000                    ; small-string discriminator len=8
  2b5efdddc  mov w2,#0x7364; movk w2,#0x6770,lsl#16        ; "dspg"
  2b5efdde4  mov x3,#0xe400000000000000                    ; len=4
  2b5efdde8  bl  0x2b5efddf4                               ; resource loader
  ```
  The helper at 0x2b5efd0b8 is identical and is called by `SmartTransitionsDSPGraphDataProvider.dspGraphText` (export 0xb6430 => 0x2b5e6d430; `bl 0x2b5efd0b8` at 0x2b5e6d448).
- Loader 0x2b5efddf4..0x2b5efe264 uses NSBundle `URLForResource:withExtension:` (selref 0x2d9f519f0 -> selector 0x1f4dd6b78) and on miss logs oslog string @0x2b5f62050 = `"DSP Graph .dspg resource missing. Name = %{public}s. Extension = %{public}s."` (adrp/add at 0x2b5efe158, os_log call at 0x2b5efe170). So resource file = `DSPGraph.dspg` (name "DSPGraph", ext "dspg"), graphName inside it = `SmartTransitions`.
- `SmartTransitionsDSPGraphDataProvider` (empty struct, VMa 0x2b5e6d534):
  - static `graphIdentifier: String` (0x2b5e6d414):
    ```
    2b5e6d414 adrp x8, 0x2b5f58000; add x8,x8,#0xa10; sub x8,x8,#0x20
    2b5e6d420 orr x1,x8,#0x8000000000000000
    2b5e6d424 mov x0,#0x15; movk x0,#0xd000,lsl#48           ; big string len=0x15=21
    ```
    real bytes = 0x2b5f58a10 = `"smartTransitionsGraph"` (21 chars; sk_all line 3519). **This is the identifier passed to AVAudioMixProcessingEffect, distinct from the dspg graphName "SmartTransitions".**
  - static `dspGraphText: String?` (0x2b5e6d430) returns the DSPGraph.dspg text (via 0x2b5efd0b8).
- `TransitionStyle`/config has a `dspGraph` field (reflstr 0x2b5f4e5fd, 0x2b5f4e66b; `DspGraphCodingKeys`, `Transition.AudioGraph` type names at 0x2b5f36520 / 0x2b5f36858) — i.e. the graph text is part of the style/config data, defaulting to the bundled dspg.
- Resource `DSPGraph.dspg` (Read-only rootfs): `graphName SmartTransitions`; boxes `AURemixFX (aufx remx appl)`, `AUFilter (aufx filt appl)`, `AUHipass1/2 (aufx hpas appl)`, `AULowpass1/2 (aufx lpas appl)`, `AUDelay (aufx dely appl)`, `AUReverb (aufx rvb2 appl)`, `Gain1..4 mix`, `BypassProperty` (bypa -> property id 21 global on all AUs). **There is no time-stretch / ts_rate box or param in the dspg.**
  - Param map examples: RXvt->AURemixFX 11 (reverb time), RXve->10 (on), RXvs->12 (send), RXvd->36 (dry), RXvw->37 (wet), RXxt->0 (beats_per_minute), RXdr->14 (delay rate), RXdf->15, RXdg->16, RXde->13; DLdt->AUDelay 1 (delay time), DLdw->0, DLfb->2, DLlf->3, DLmi...; RVdw->AUReverb2 0, RVga->1, RVmi->2, RVma->3, RVlf->4, RVhf->5, RVrr->6, RVdw; HP/LP/Filter params as expected; `bypa` property 21.

## 2. Who drives/renders the graph (HIGH confidence on architecture, MEDIUM on exact call site)

The graph is **not** rendered by an AUGraph/AVAudioEngine in `_SonicKit_MusicKit` or SonicKit. It is handed to AVFoundation as an **AVAudioMix processing effect**:

- `_SonicKit_MusicKit` undefined imports (sk_syms.txt flags 0x01): `_OBJC_CLASS_$_AVAudioMixProcessingEffect`, `_OBJC_CLASS_$_AVAudioMixProcessingEffectParameter`, `_OBJC_CLASS_$_AVAudioMixProcessingEffectScheduledParameterEvent`, `_OBJC_CLASS_$_AVAudioMixInputParameters`, `_OBJC_CLASS_$_AVMutableAudioMix`, `_OBJC_CLASS_$_AVMutableAudioMixInputParameters`.
- `_SonicKit_MusicKit` `__objc_selrefs` (VA 0x2d9f519d8): 0x2d9f51af0 -> selector 0x1f5a99110 `initWithDSPGraphText:properties:parameterSchedule:identifier:`; 0x2d9f51a08 -> `addEffect:`; 0x2d9f51b18 -> `initWithParameters:at:`; 0x2d9f51b98 -> `setInputParameters:`; 0x2d9f51bd8 -> `setVolumeRampFromStartVolume:toEndVolume:timeRange:`; 0x2d9f51a20 -> `audioMixInputParametersWithTrack:`; 0x2d9f519f0 -> `URLForResource:withExtension:`.
- nlist has ld-generated selector stubs `_objc_msgSend$initWithDSPGraphText:properties:parameterSchedule:identifier:` at 0x2b5f795c0, `_objc_msgSend$addEffect:`, etc. (n_sect=22 = __auth_stubs). Note: the __auth_stubs bytes are not materialized in subcache .69 (read as zero), and no direct BL to those stub addresses was found in `__text`; the concrete call site was not traced within the timebox. It is almost certainly inside the transition-data builder reached from `NESC.loadTransitionData` (export 0xa4950 => 0x2b5e5b950..0x2b5e5bbf0).
- `SmartTransitionData` fields (Swift type descriptor) include `outgoingSongAudioMix: AVAudioMix?`, `incomingSongAudioMix: AVAudioMix?` (getters 0x2b5e69144 / 0x2b5e69170), `outgoingSongTransitionData`, `incomingSongTransitionData`, `fullTransitionData`. So `_SonicKit_MusicKit` builds the per-song AVAudioMix objects (graph effect + volume ramps) and returns them to the playback engine through `NES.loadTransitionData`.
- AVFCore implements `AVAudioMixProcessingEffect`: class-name string at AVFCore VA 0x1946bfc94 (image base 0x1944c0000, subcache .05 file off 69991572). Nearby AVFCore strings (file offsets 69991457, 69954863, 69940098): `<AVAudioMixInputParameters: %p, input parameters = %@>` description containing `track ID: %d, audioTimePitchAlgorithm: %@, audioTapProcessor: %p, volume mix: %@`; assertions `Sent same instance of AVAudioMixProcessingEffect multiple times`, `Sent multiple or mutually exclusive instances of an effect type`, `Sent unknown effect type`; type name `AVAudioMixEffect`. This shows the processing effect lives on the **same AVAudioMixInputParameters object that also carries `audioTimePitchAlgorithm`, the audio tap, and the volume ramp mix**.
- Selector/method-name strings live in the shared ObjC read-only segment `/usr/lib/libobjc.A.dylib __OBJC_RO` (VA 0x1f4753218..0x1fb...): `initWithDSPGraphText:properties:parameterSchedule:identifier:` @0x1f5a99110, `initWithParameters:at:` @0x1f5a9a817, `setInputParameters:` @0x1f5aa2309, `addEffect:` @0x1f55f8650. No occurrence of `initWithDSPGraphText` in AudioDSPGraph/AudioDSPManager/AVFAudio binaries (only AVFCore's class + shared ObjC strings), so AVFCore is the owning framework; AudioDSPGraph is likely used underneath by AVFCore (AudioDSPGraph/AudioDSPManager/AudioToolboxCore/AudioToolbox contain "dspg" strings at e.g. AudioDSPGraph 0x216342b3a/0x216342d3e, AudioToolboxCore 0x19ebedd5c/0x19ebf206a, AudioToolbox 0x1ade9b6c6 — graph-file parsing engine, not inspected further).

### Automation -> AU parameters (HIGH confidence on path, MEDIUM on exact time base)

- Style JSON parameter IDs (e.g. `remixfx_reverb_time`, `fx_delay_delay_time`, `fx_reverb_min_delay_time`, `remixfx_lfo_phase_sync`, `remixfx_gater_rate`, `remixfx_flanger_rate`, `remixfx_beats_per_minute`, `ts_rate`, `out_gain`, `player_gain`, `bypa`) live in `__cstring` 0x2b5f59160..0x2b5f59840.
- `Transition.AutomationEffectParameter` has 69 static entries in `__DATA_CONST __const` 0x2d9f50d40..0x2d9f51910 (56 B: id String [graph param ID, e.g. "RXvt"], ClosedRange<Double> valueRange, defaultValue, styleParameterID String). Static getters are tiny `adrp x0, 0x2d9f51xxx; add x0,x0,#imm; ret` accessors (e.g. 0x2b5efefb8 returns &0x2d9f51018 = remixFXReverbTime). These give the style param -> graph param mapping and validation ranges (see re-notes/aep_table.txt). Notably `ts_rate` (range 0.03125..32, default 1) and `out_gain` (0..1, default 0) and `bypa` are in this same table, but `ts_rate` is NOT a dspg graph param.
- The renderer converts schedule automations into AVFoundation objects: `AVAudioMixProcessingEffectParameter` + `AVAudioMixProcessingEffectScheduledParameterEvent` (`initWithParameters:at:`), collected into the `parameterSchedule` passed to `initWithDSPGraphText:properties:parameterSchedule:identifier:`; track gains/ramps go through `setVolumeRampFromStartVolume:toEndVolume:timeRange:`; the effect is added to `AVMutableAudioMixInputParameters` (`addEffect:`, `audioMixInputParametersWithTrack:`, `setInputParameters:` on `AVMutableAudioMix`). AVAudioMixProcessingEffect/AVFCore (-> AudioDSPGraph) then applies the schedule to the DSPGraph graph params -> `wireGraphParam` -> AU parameter (e.g. RXvt = AURemixFX param 11). The exact AVFCore/AudioDSPGraph parameter-write code was not decoded (timeboxed).

## 3. Time-stretch is a separate mechanism from the graph (HIGH confidence)

- `SmartTransitionSongData` has `speedRampMappings: [CMTimeMapping]?` (export 0xb207c), `averagePlaybackRateAsDominantTrack`, `advanceTimeForOverlappedPlayback`, `transitionPivotPoint`, `downbeats`. The Transition model has `TimeStretchingState{songTime, stretchedSongTime}`, `TimeStretchingSchedule` with per-song `TimeStretchingStep{timeRange: PlaybackTimeRange, playbackRate: Double}`, `PlaybackTime{songTime, stretchedSongTime, transitionTime}`, `PlaybackAlignmentSchedule`, `SongSchedule` (automations with PlaybackTime). So the TIME_STRETCHING section of the style JSON (`ts_rate` ramps) is scheduled in the transition model and realized as **CMTimeMapping speed ramps** in the playback/composition pipeline, not by the SmartTransitions dspg.
- The style document (TransitionStyles.json, 293 KB) has 34 `ts_rate` automations under `TIME_STRETCHING` (e.g. style 16/20 tempo rides), 41 `out_gain` under `RECEIVE_MIXER`, plus `REMIX_FX`, `AUX_REVERB`, `LOW_PASS`, `HI_PASS`, `SEND_MIXER` sections.

## 4. Pre- vs post-time-stretch ordering: what is proven vs inferred

Proven:
- The graph contains no time-stretch node/param, and the time-stretch is expressed as CMTimeMappings/rate ramps in the transition model/song data. So the two are distinct stages.
- The graph is an `AVAudioMixProcessingEffect` attached to `AVAudioMixInputParameters` on a per-song `AVAudioMix`, alongside `audioTimePitchAlgorithm` (AVFCore).
- Schedule/volume-ramp times are CMTime values on the AVAudioMixItem/track timeline; the Transition model computes distinct songTime vs stretchedSongTime vs transitionTime clocks and the renderer receives both the per-song audio mix and speedRampMappings (it must map PlaybackTime automations into whatever clock the mix/player uses).

Not proven (timeboxed):
- The internal order inside AVFCore between the audio-mix processing effect (DSPGraph) and the time-pitch stage configured by `audioTimePitchAlgorithm`/time mapping. No disassembly of AVFCore's audio mix render chain was completed.
- Which clock the renderer uses when converting `PlaybackTime` into `AVAudioMixProcessingEffectScheduledParameterEvent` times (source songTime vs stretched/presentation time) was not decoded.

Best inference (MEDIUM confidence): AVAudioMix and AVAudioMixInputParameters (volume ramps, audio tap, effects, audioTimePitchAlgorithm) operate on the player item's presentation timeline; a time-mapped composition stretches/rate-scales source audio into that timeline. The graph is therefore applied at the audio-mix stage on the item/presentation timeline, i.e. **after time-stretch**, so AURemixFX/AUDelay/AUReverb time constants (delay time DLdt, reverb time RXvt, reverb min/max delay, LFO/gater/flanger/repeater/phaser/tape-stop rates RXdr/RXgr/RXfr/RXsr/RXpr/RXtr) are in **output/transition seconds**, while cutoffs/gains/dry-wet/feedback are rate-independent. If instead the AVFoundation mix stage is inserted before the time-pitch unit, the graph sees source-rate(ish) audio and constants are in song seconds. This is the single remaining decisive check.

How to settle it quickly next round:
1. In AVFCore (0x1944c0000): locate the implementation of `AVAudioMixProcessingEffect` / `AVAudioMixInputParameters` effect scheduling (class list / ivar "AVAudioMixEffect"; strings at .05 file offsets 69940098/69954863/69991457) and trace where processing-effect audio is produced vs the `audioTimePitchAlgorithm` AU (AUTimePitch/NewTimePitch); look for an `MTAudioProcessingTap`-like chain in MediaToolbox/AVFCore.
2. In `_SonicKit_MusicKit`: find the internal builder of `SmartTransitionData` called from `NESC.loadTransitionData` (0x2b5e5b950); identify the clock used for `initWithParameters:at:` / `setVolumeRamp...timeRange:` (compare against `SongSchedule` accessors `songTime(at:)`, `playbackRate(at:)`, `PlaybackTime` accessors and `TimeStretchingSchedule`). The auth-stub call sites (`_objc_msgSend$...` at 0x2b5f79xxx) need resolving in a subcache mapping that contains __auth_stubs (not present/zero in .69 file view).
3. `AudioDSPGraph` / `AudioDSPManager` / `AudioToolboxCore` for the `DSPGraph` class receiving graph text/properties/parameter schedule and whether it gets a separate time-stretch node.

## 5. Implications for our app (AutoMixEffectProcessor)

- Apple's architecture: the effect graph (AURemixFX + filters/delay/reverb) is driven by AVFoundation at the audio-mix stage with a precomputed parameter schedule; the tempo/time-stretch is a separate CMTimeMapping speed-ramp mechanism. Our app runs effects pre-stretch with song-time constants; if Apple's mix stage is post-stretch (best inference), then under tempo rides (styles 16/20 up to 1.13x/1.29x):
  - rate-independent params (cutoffs, gains, dry/wet, feedback, on/off, filter types, bypass) are unaffected;
  - time-constant params (delay time, reverb decay/time, min/max delay, LFO/gater/flanger/repeater/phaser/tape-stop rates, and any time-based smoothing) differ by the instantaneous rate (up to +13%/+29% relative timing), and their absolute output-time duration is what matters musically only in song/beat terms if they are scaled.
  - Also `ts_rate` range is 0.03125..32 (though style ramps 16/20 stay modest).
- Recommendation: either (a) apply the time-constant FX parameters post-stretch (or scale them by instantaneous playback rate r so that output seconds = song seconds / r... precisely: to obtain a delay of D song-seconds at rate r, set output-time constant D/r if DSP runs post-stretch), or (b) verify Apple's ordering with the AVFCore test above before changing; if Apple is pre-stretch, keep our current song-time model. Add a regression check for styles 16 and 20 (tempo rides 1.13x/1.29x) comparing delay/reverb/LFO effective durations.
- For And-Mix parity: AURemixFX (SonicAudioUnits CLiveRemixerFX) and the AUX reverb (`aufx rvb2 appl` = system AUReverb2) are separate chains in the dspg, consistent with the README note that SonicAudioUnits is not the AUX branch. Graph param ranges/defaults are in re-notes/aep_table.txt; the dspg parameter->AU parameter mapping is in DSPGraph.dspg.

## 6. Key artifacts / addresses cheat-sheet

- `_SonicKit_MusicKit`: subcache .69, VA 0x2b5db7000; exports 0x2b5e6d414 (graphIdentifier), 0x2b5e6d430 (dspGraphText), 0x2b5e6d534 (Provider VMa), 0x2b5e5b950 (NESC.loadTransitionData), 0x2b5e69144/0x2b5e69170 (outgoing/incomingSongAudioMix), 0x2b5e6a494 (SmartTransitionRenderer VMa); strings "smartTransitionsGraph" @0x2b5f58a10, "TransitionStyles" @0x2b5f59120, oslog "DSP Graph .dspg resource missing..." @0x2b5f62050; dspg loader 0x2b5efd0b8 / 0x2b5efddf4; AutomationEffectParameter statics 0x2d9f50d40..0x2d9f51910; selrefs 0x2d9f519d8.
- AVFCore: base 0x1944c0000, class-name string "AVAudioMixProcessingEffect" @0x1946bfc94; AVAudioMixInputParameters description/assertion strings in subcache .05 at file offsets 69940098, 69954863, 69991457.
- Shared ObjC selector strings: libobjc.A.dylib __OBJC_RO @0x1f4753218 size 0x767a018; selectors 0x1f5a99110, 0x1f5a9a817, 0x1f5aa2309, 0x1f55f8650.
- AudioDSPGraph base 0x21625f000; AudioDSPManager 0x23a34d000; AVFAudio 0x1b44bb000; MediaToolbox 0x19ec29000; SonicAudioUnits 0x2ad60e000.
