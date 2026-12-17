package dev.amautomix.automix.integration

import dev.amautomix.automix.model.TransitionInfo

/**
 * Style-scalar resolution the 27.2.1 engine performs through `MappedAutomationValue` at schedule
 * time (macOS 26B131: DefaultSteppedTransitionScheduler -> the style -> schedule builder, and
 * TahoePlanner27.resolveLane): the scalar values `bpm` / `beat_length` / `dynamic_beat_length`
 * are resolved against the lane's own region beat grid, not the whole-song average. The whole
 * song tempo is only the fallback when no beat grid covers the region.
 */
object StyleScalars {
    /**
     * Beat intervals inside a candidate region. `am_apple_beat_matched_rates` receives the
     * candidate's full event-ordinal span (lastBeat - firstBeat); this model counts the beats
     * that fall inside [startSec, endSec), falling back to the average tempo when the analysis
     * carries no beat grid.
     */
    fun beatIntervals(info: TransitionInfo, startSec: Double, endSec: Double): Double {
        if (!(endSec > startSec)) return 0.0
        val count = info.beats.count { it.time >= startSec - 1e-9 && it.time < endSec - 1e-9 }
        if (count > 0) return count.toDouble()
        val bpm = if (info.averageTempo > 0.0 && info.averageTempo.isFinite()) info.averageTempo else 120.0
        val beatsPerBar = info.beatsPerBar.coerceAtLeast(1)
        val barSeconds = 60.0 / bpm * beatsPerBar
        return (endSec - startSec) / barSeconds * beatsPerBar
    }

    /**
     * The lane's region tempo: `round(120 * beatCount / regionSpan) * 0.5` (26B131 eae75c),
     * falling back to the caller's song tempo when no beat grid covers the region or the
     * rounded value falls outside 20..300.
     */
    fun nativeRegionBpm(
        info: TransitionInfo,
        startSec: Double,
        endSec: Double,
        fallback: Double,
    ): Double {
        val span = endSec - startSec
        if (!(span > 0.0)) return fallback
        val beats = beatIntervals(info, startSec, endSec)
        if (!(beats > 0.0)) return fallback
        val rounded = kotlin.math.round(120.0 * beats / span) * 0.5
        return if (rounded >= 20.0 && rounded <= 300.0) rounded else fallback
    }

    /** dynamic_beat_length: half tempo above 120 BPM (Hiphop Delay, TahoePlanner27.resolveLane). */
    fun dynamicBeatLengthSec(bpm: Double): Double {
        val safe = if (bpm > 20.0 && bpm < 300.0) bpm else 120.0
        return 60.0 / (if (safe > 120.0) safe * 0.5 else safe)
    }
}
