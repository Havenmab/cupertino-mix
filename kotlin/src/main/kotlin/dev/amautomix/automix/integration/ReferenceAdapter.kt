package dev.amautomix.automix.integration

import dev.amautomix.automix.catalog.StyleCatalog
import dev.amautomix.automix.model.Beat
import dev.amautomix.automix.model.Downbeat
import dev.amautomix.automix.model.LoudnessModel
import dev.amautomix.automix.model.LoudnessSample
import dev.amautomix.automix.model.Phrase
import dev.amautomix.automix.model.Section
import dev.amautomix.automix.model.StableRange
import dev.amautomix.automix.model.TempoSegment
import dev.amautomix.automix.model.Tonality
import dev.amautomix.automix.model.TonalityMode
import dev.amautomix.automix.model.TonalityRules
import dev.amautomix.automix.model.TonalityTag
import dev.amautomix.automix.model.TonalityTonic
import dev.amautomix.automix.model.TransitionInfo
import dev.amautomix.automix.model.VocalActivityRegion
import dev.amautomix.automix.planner.AutoMixPlanner
import dev.amautomix.automix.planner.FallbackPlan
import dev.amautomix.automix.planner.LoudnessProvider
import dev.amautomix.automix.planner.PlannedTransition
import dev.amautomix.automix.planner.PlannerInput
import dev.amautomix.automix.planner.StrategyFamily
import dev.amautomix.automix.planner.TimeSpan
import dev.amautomix.automix.render.PureDataRenderer
import dev.amautomix.automix.render.RenderProgram
import dev.amautomix.automix.render.RenderRequest
import dev.amautomix.automix.render.TimeRegion
import dev.amautomix.automix.scheduler.RateSchedule
import kotlin.math.abs

/**
 * Minimal per-song input the reference adapter needs, mirroring what a host feeds the 27.2.1
 * decision chain (the Apple audio-analysis beat/bar grid, the StructuralFeatures markers and the
 * BeatNet loudness/vocal maps). Times are song-local seconds unless a field says `Ms`.
 */
data class ReferenceTrack(
    val durationSeconds: Double,
    /** Beat times (ms), Apple's audio-analysis `beatsInMilliseconds`. */
    val beatsMs: List<Long> = emptyList(),
    /** Bar/downbeat times (ms), Apple's `barsInMilliseconds`. */
    val barsMs: List<Long> = emptyList(),
    val bpm: Double = 120.0,
    val bpmBeginning: Double? = null,
    val bpmEnding: Double? = null,
    /** Apple key, e.g. "D minor" / "F# major". */
    val key: String? = null,
    /** Vocal-activity regions (Apple vocalActivity or the InstrumentActivity fallback). */
    val vocalRegions: List<VocalActivityRegion> = emptyList(),
    /** StructuralFeatures model section marker starts (s); empty -> every 8 bars. */
    val structureSections: List<Double> = emptyList(),
    /** StructuralFeatures model phrase marker starts (s); empty -> every 8 bars. */
    val structurePhrases: List<Double> = emptyList(),
    /** Apple catalog genre ids (relationship genres, root "Music" 34 already removed). */
    val genres: Set<Int> = emptySet(),
    /** Whole-song loudness curve (dB vs song seconds). */
    val loudness: List<LoudnessSample> = emptyList(),
)

/** One planned transition: beat-matched style or the A1 fallback candidate. */
data class ReferenceDecision(
    val styleId: Int,
    val styleName: String,
    /** The beat-matched family; null for the fallback candidate (style 0 Gapless / 1 cross-fade). */
    val family: StrategyFamily?,
    val relationship: Double,
    val score: Double,
    val outgoingRegion: TimeSpan,
    val incomingRegion: TimeSpan,
    val outgoingEndRate: Double,
    val incomingStartRate: Double,
    /** Style program (pure-data render); null when the catalog has no entry for the style. */
    val render: RenderProgram?,
    /** A1 fallback candidate (regions, gain ramps, dead-air); null for a beat-matched winner. */
    val fallback: FallbackPlan?,
    /** True when the fallback is the dead-air/gapless variant (style 0). */
    val deadAir: Boolean,
    /** Gate diagnostics (one line per family/style, plus the chosen path). */
    val diagnostics: List<String>,
)

/**
 * Reference integration of the decision chain: builds the planner's [TransitionInfo] from raw
 * analysis arrays, derives the tonality tag / vocal flags / loudness provider, runs
 * [AutoMixPlanner.plan] (with the genre-gate fallback described below), builds the per-lane rate
 * lanes and the style program through [PureDataRenderer], and maps a declined pair to the A1
 * fallback candidate. A host can copy this wiring into its own player integration; the Android
 * side of the client (analysis decoders, Media3 processors, controller) is deliberately not
 * part of this module.
 */
object ReferenceAdapter {
    private const val DEFAULT_BEATS_PER_BAR = 4
    private const val PHRASE_BARS = 8
    private const val SECTION_BARS = 8
    private const val MIN_RATE = 0.5
    private const val MAX_RATE = 2.0
    private const val FALLBACK_STYLE_ID = 1
    private const val FALLBACK_STYLE_NAME = "constant-power cross-fade"
    private const val DEAD_AIR_STYLE_ID = 0
    private const val DEAD_AIR_STYLE_NAME = "Gapless"
    private const val FALLBACK_POLICY_SCORE = 1.0
    private const val DEAD_AIR_POLICY_SCORE = 2.0
    private const val MIN_DEAD_AIR_SECONDS = 0.3

    /**
     * The [TransitionInfo] the planner consumes. Beats/bars come from the analysis grid; the
     * StructuralFeatures section markers snap to the four-bar phrase grid (TahoeFlexEvent
     * .snapSectionsToPhraseGrid); phrases/sections fall back to eight-bar spans derived from the
     * downbeats. Beats per bar counts the beats in the first bar.
     */
    fun transitionInfo(track: ReferenceTrack): TransitionInfo {
        val durationSeconds = track.durationSeconds
        val beatsMs = track.beatsMs
        if (beatsMs.isEmpty()) return TransitionInfo()
        val barsMs = track.barsMs
        val sectionStarts = sectionStartBars(barsMs)
        val modelSections = track.structureSections.filter { it.isFinite() && it >= 0.0 }
        val boundaryBars = if (modelSections.isNotEmpty()) {
            phraseGridBoundaryBars(barsMs, modelSections)
        } else {
            sectionStarts
        }
        val downbeats = barsMs.mapIndexed { index, ms ->
            Downbeat(time = ms / 1000.0, barIndex = index, sectionBoundary = boundaryBars.contains(index))
        }
        val beats = beatsMs.mapIndexed { index, ms -> Beat(time = ms / 1000.0, index = index) }
        val bpm = track.bpm
        val modelPhrases = track.structurePhrases.filter { it.isFinite() && it >= 0.0 }
        return TransitionInfo(
            beats = beats,
            downbeats = downbeats,
            phrases = if (modelPhrases.isNotEmpty()) {
                spansOf(modelPhrases, durationSeconds) { s, e, i -> Phrase(s, e, i) }
            } else {
                phrasesOf(barsMs, durationSeconds)
            },
            sections = if (modelSections.isNotEmpty()) {
                spansOf(modelSections, durationSeconds) { s, e, i -> Section(s, e, i) }
            } else {
                sectionsOf(barsMs, durationSeconds)
            },
            averageTempo = bpm,
            beatsPerBar = beatsPerBarOf(beatsMs, barsMs),
            expectedStereoDuration = durationSeconds,
            tempoSegments = tempoSegments(track, durationSeconds, bpm),
            beatStabilityMap = tempoSegments(track, durationSeconds, bpm).map { segment ->
                StableRange(startTime = segment.startTime, endTime = segment.endTime)
            },
        )
    }

    /** `Tonality` from an Apple key string like "D minor" / "F# major"; null when unparsable. */
    fun tonalityOf(key: String?): Tonality? {
        val tokens = key?.replace('\u266f', '#')?.replace('\u266d', 'b')?.trim()?.split(Regex("\\s+")) ?: return null
        if (tokens.size != 2) return null
        val tonic = tonicOf(tokens[0]) ?: return null
        val mode = when (tokens[1].lowercase()) {
            "major" -> TonalityMode.MAJOR
            "minor" -> TonalityMode.MINOR
            else -> return null
        }
        return Tonality(tonic, mode)
    }

    private fun tonicOf(name: String): TonalityTonic? = when (name.trim().lowercase()) {
        "a" -> TonalityTonic.A
        "a#", "bb" -> TonalityTonic.B_FLAT
        "b" -> TonalityTonic.B
        "c" -> TonalityTonic.C
        "c#", "db" -> TonalityTonic.D_FLAT
        "d" -> TonalityTonic.D
        "d#", "eb" -> TonalityTonic.E_FLAT
        "e" -> TonalityTonic.E
        "f" -> TonalityTonic.F
        "f#", "gb" -> TonalityTonic.G_FLAT
        "g" -> TonalityTonic.G
        "g#", "ab" -> TonalityTonic.A_FLAT
        else -> null
    }

    /** > 0 compatible, 0 missing, < 0 incompatible (dig-tonality.md §4). */
    fun tonalityTag(outgoingKey: String?, incomingKey: String?): Int {
        val lead = tonalityOf(outgoingKey) ?: return 0
        val follow = tonalityOf(incomingKey) ?: return 0
        return TonalityTag.gateValue(TonalityRules.relationship(lead, follow), melodicnessInsignificant = false)
    }

    /** Significant vocal region at or before the incoming's first phrase start. */
    fun leadingVocals(incoming: ReferenceTrack, info: TransitionInfo): Boolean {
        if (incoming.vocalRegions.isEmpty()) return false
        return LoudnessModel.leadingVocals(incoming.vocalRegions, info.firstPhraseStartTime ?: 0.0)
    }

    /**
     * Per-lane tempo-ride rates: outgoing 1x -> outgoingEndRate and incoming incomingStartRate ->
     * 1x (am_apple_beat_matched_rates). Relationship picks the octave multiplier index
     * (0.5 / 1.0 / 2.0). Falls back to 1x when the region has no usable beat span.
     */
    fun rideRates(
        outgoingInfo: TransitionInfo,
        outgoingRegion: TimeSpan,
        incomingInfo: TransitionInfo,
        incomingRegion: TimeSpan,
        relationship: Double,
    ): Pair<Double, Double> {
        val relationshipIndex = when {
            relationship < 1.0 -> 0
            relationship > 1.0 -> 2
            else -> 1
        }
        val rates = RateSchedule.beatMatchedRates(
            outgoingStart = outgoingRegion.start,
            outgoingEnd = outgoingRegion.end,
            incomingStart = incomingRegion.start,
            incomingEnd = incomingRegion.end,
            outgoingIntervals = StyleScalars.beatIntervals(outgoingInfo, outgoingRegion.start, outgoingRegion.end),
            incomingIntervals = StyleScalars.beatIntervals(incomingInfo, incomingRegion.start, incomingRegion.end),
            relationshipIndex = relationshipIndex,
        ) ?: return 1.0 to 1.0
        return rates.outgoingEnd to rates.incomingStart
    }

    /**
     * Plans the pair: beat-matched winner first, then the A1 fallback candidate. The genre gate
     * follows the 27.2.1 families; when it matches no family at all (Apple's genre
     * relationships sometimes answer only the root "Music", and genres such as Soundtrack are
     * in no family's allowed set) the generic filtered cross-fade family is retried with the
     * genre gate bypassed, so such pairs still get a beat-matched cross-fade instead of
     * dead-air/gapless. This retry is an implementation choice, not native 27.2.1 behaviour;
     * pass [enableGenreFallback] = false to reproduce the native fallback tier for those pairs.
     */
    fun plan(
        outgoing: ReferenceTrack,
        incoming: ReferenceTrack,
        catalog: StyleCatalog,
        enableGenreFallback: Boolean = true,
    ): ReferenceDecision? {
        if (outgoing.durationSeconds <= 1.0 || incoming.durationSeconds <= 1.0) return null
        if (outgoing.genres.isEmpty() || incoming.genres.isEmpty()) return null
        val outgoingInfo = transitionInfo(outgoing)
        val incomingInfo = transitionInfo(incoming)
        if (outgoingInfo.downbeatList.size < 2 || incomingInfo.downbeatList.size < 2) return null

        val planner = AutoMixPlanner(catalog = catalog, loudness = loudnessProvider(outgoing, incoming))
        val input = PlannerInput(
            outgoing = outgoingInfo,
            incoming = incomingInfo,
            outgoingGenres = outgoing.genres,
            incomingGenres = incoming.genres,
            tonalityTag = tonalityTag(outgoing.key, incoming.key),
            leadingVocals = leadingVocals(incoming, incomingInfo),
            leadVocals = outgoing.vocalRegions,
            followVocals = incoming.vocalRegions,
        )
        val diagnostics = ArrayList<String>()
        var decision = planner.plan(input, diagnostics)
        if (decision == null && enableGenreFallback && diagnostics.any { it.startsWith("families=[]") }) {
            val ungated = ArrayList<String>()
            decision = planner.plan(
                input,
                ungated,
                families = listOf(StrategyFamily.BEAT_MATCHED_FILTERED_CROSSFADE),
                ignoreGenreGate = true,
            )
            diagnostics += ungated
            if (decision != null) diagnostics += "genre-gate-bypass"
        }
        if (decision != null) {
            return beatMatchedDecision(decision, outgoing, incoming, catalog, diagnostics)
        }
        return fallbackDecision(planner, input, outgoing, incoming, catalog, diagnostics)
    }

    private fun beatMatchedDecision(
        decision: PlannedTransition,
        outgoing: ReferenceTrack,
        incoming: ReferenceTrack,
        catalog: StyleCatalog,
        diagnostics: List<String>,
    ): ReferenceDecision {
        val outgoingInfo = transitionInfo(outgoing)
        val incomingInfo = transitionInfo(incoming)
        val outgoingRegion = TimeSpan(decision.outgoing.startSec, decision.outgoing.endSec)
        val incomingRegion = TimeSpan(decision.incoming.startSec, decision.incoming.endSec)
        val rates = rideRates(outgoingInfo, outgoingRegion, incomingInfo, incomingRegion, decision.relationship)
        val outgoingEndRate = rates.first.coerceIn(MIN_RATE, MAX_RATE)
        val incomingStartRate = rates.second.coerceIn(MIN_RATE, MAX_RATE)
        val styleDef = catalog.byId(decision.styleId)
        val outgoingBpm = StyleScalars.nativeRegionBpm(
            outgoingInfo, outgoingRegion.start, outgoingRegion.end, outgoingInfo.averageTempo,
        )
        val incomingBpm = StyleScalars.nativeRegionBpm(
            incomingInfo, incomingRegion.start, incomingRegion.end, incomingInfo.averageTempo,
        )
        val render = styleDef?.let { style ->
            PureDataRenderer().render(
                RenderRequest(
                    style = style,
                    outgoingRegion = TimeRegion(outgoingRegion.start, outgoingRegion.end),
                    incomingRegion = TimeRegion(incomingRegion.start, incomingRegion.end),
                    outgoingBpm = outgoingBpm,
                    incomingBpm = incomingBpm,
                    transitionSeconds = outgoingRegion.end - outgoingRegion.start,
                    outgoingDynamicBeatLengthSec = StyleScalars.dynamicBeatLengthSec(outgoingBpm),
                    incomingDynamicBeatLengthSec = StyleScalars.dynamicBeatLengthSec(incomingBpm),
                ),
            )
        }
        return ReferenceDecision(
            styleId = decision.styleId,
            styleName = decision.styleName,
            family = decision.family,
            relationship = decision.relationship,
            score = decision.score,
            outgoingRegion = outgoingRegion,
            incomingRegion = incomingRegion,
            outgoingEndRate = outgoingEndRate,
            incomingStartRate = incomingStartRate,
            render = render,
            fallback = null,
            deadAir = false,
            diagnostics = diagnostics,
        )
    }

    private fun fallbackDecision(
        planner: AutoMixPlanner,
        input: PlannerInput,
        outgoing: ReferenceTrack,
        incoming: ReferenceTrack,
        catalog: StyleCatalog,
        diagnostics: List<String>,
    ): ReferenceDecision? {
        val fallback = planner.fallbackPlan(
            input = input,
            leadSeconds = outgoing.durationSeconds,
            followSeconds = incoming.durationSeconds,
            outgoingLoudness = outgoing.loudness,
            incomingLoudness = incoming.loudness,
        ) ?: return null
        val deadAir = fallback.deadAir
        val gapless = fallback.gaplessGains
        val deadAirChoice = deadAir != null && gapless != null && gapless.size == 2 &&
            deadAir.outgoing.end - deadAir.outgoing.start >= MIN_DEAD_AIR_SECONDS &&
            deadAir.incoming.end - deadAir.incoming.start >= MIN_DEAD_AIR_SECONDS
        val styleId = if (deadAirChoice) DEAD_AIR_STYLE_ID else FALLBACK_STYLE_ID
        val styleName = catalog.byId(styleId)?.name
            ?: if (deadAirChoice) DEAD_AIR_STYLE_NAME else FALLBACK_STYLE_NAME
        val regions = if (deadAirChoice) {
            TimeSpan(deadAir!!.outgoing.start, deadAir.outgoing.end) to
                TimeSpan(deadAir.incoming.start, deadAir.incoming.end)
        } else {
            TimeSpan(fallback.regions.outgoing.start, fallback.regions.outgoing.end) to
                TimeSpan(fallback.regions.incoming.start, fallback.regions.incoming.end)
        }
        return ReferenceDecision(
            styleId = styleId,
            styleName = styleName,
            family = null,
            relationship = 1.0,
            score = if (deadAirChoice) DEAD_AIR_POLICY_SCORE else FALLBACK_POLICY_SCORE,
            outgoingRegion = regions.first,
            incomingRegion = regions.second,
            outgoingEndRate = 1.0,
            incomingStartRate = 1.0,
            render = null,
            fallback = fallback,
            deadAir = deadAirChoice,
            diagnostics = diagnostics + if (deadAirChoice) "fallback-dead-air" else "fallback-crossfade",
        )
    }

    private fun loudnessProvider(outgoing: ReferenceTrack, incoming: ReferenceTrack): LoudnessProvider {
        val outgoingSamples = outgoing.loudness.takeIf { it.isNotEmpty() }
        val incomingSamples = incoming.loudness.takeIf { it.isNotEmpty() }
        if (outgoingSamples == null && incomingSamples == null) return LoudnessProvider.NONE
        return object : LoudnessProvider {
            override fun trailingLoudnessRatio(
                incoming: TransitionInfo,
                startSec: Double,
                endSec: Double,
                leadingVocals: Boolean,
            ): Double? {
                val samples = incomingSamples ?: return null
                val times = LoudnessModel.windowTimes(startSec, endSec)
                return LoudnessModel.trailingLoudnessRatio(samples, times[0], times[1], times[1], times[2])
            }

            override fun outgoingLoudnessPasses(info: TransitionInfo, startSec: Double, endSec: Double): Boolean {
                val samples = outgoingSamples ?: return true
                if (samples.none { it.songTime >= startSec && it.songTime <= endSec }) return true
                return LoudnessModel.outgoingLoudnessGate(samples, startSec, endSec)
            }
        }
    }

    private fun beatStabilityMap(track: ReferenceTrack, durationSeconds: Double, bpm: Double): List<StableRange> =
        tempoSegments(track, durationSeconds, bpm).map { segment ->
            StableRange(startTime = segment.startTime, endTime = segment.endTime)
        }

    private fun tempoSegments(track: ReferenceTrack, durationSeconds: Double, bpm: Double): List<TempoSegment> {
        val beginning = track.bpmBeginning?.takeIf { it > 0.0 } ?: return emptyList()
        val ending = track.bpmEnding?.takeIf { it > 0.0 } ?: return emptyList()
        if (abs(beginning - ending) < 0.5) return listOf(TempoSegment(0.0, durationSeconds, bpm))
        val middle = durationSeconds * 0.5
        return listOf(
            TempoSegment(0.0, middle, beginning),
            TempoSegment(middle, durationSeconds, ending),
        )
    }

    private fun beatsPerBarOf(beatsMs: List<Long>, barsMs: List<Long>): Int {
        if (barsMs.size < 2) return DEFAULT_BEATS_PER_BAR
        val from = barsMs[0]
        val to = barsMs[1]
        if (to <= from) return DEFAULT_BEATS_PER_BAR
        val count = beatsMs.count { it >= from && it < to }
        return if (count in 1..DEFAULT_BEATS_PER_BAR * 2) count else DEFAULT_BEATS_PER_BAR
    }

    private fun sectionStartBars(barsMs: List<Long>): Set<Int> {
        if (barsMs.isEmpty()) return emptySet()
        val starts = HashSet<Int>()
        var index = 0
        while (index < barsMs.size) {
            starts.add(index)
            index += SECTION_BARS
        }
        return starts
    }

    private inline fun <T> spansOf(times: List<Double>, durationSeconds: Double, build: (Double, Double, Int) -> T): List<T> {
        val sorted = times.sorted().distinct()
        return sorted.mapIndexed { index, start ->
            val end = sorted.getOrNull(index + 1) ?: durationSeconds
            build(start, maxOf(start, end), index)
        }
    }

    private fun phrasesOf(barsMs: List<Long>, durationSeconds: Double): List<Phrase> {
        if (barsMs.isEmpty()) return emptyList()
        val starts = ArrayList<Double>()
        var index = 0
        while (index < barsMs.size) {
            starts.add(barsMs[index] / 1000.0)
            index += PHRASE_BARS
        }
        return starts.mapIndexed { i, start ->
            val end = starts.getOrNull(i + 1) ?: durationSeconds
            Phrase(startTime = start, endTime = maxOf(start, end), index = i)
        }
    }

    private fun sectionsOf(barsMs: List<Long>, durationSeconds: Double): List<Section> {
        if (barsMs.isEmpty()) return emptyList()
        val starts = ArrayList<Double>()
        var index = 0
        while (index < barsMs.size) {
            starts.add(barsMs[index] / 1000.0)
            index += SECTION_BARS
        }
        return starts.mapIndexed { i, start ->
            val end = starts.getOrNull(i + 1) ?: durationSeconds
            Section(startTime = start, endTime = maxOf(start, end), index = i)
        }
    }

    /**
     * TahoeFlexEvent.snapSectionsToPhraseGrid (25G83 0x27ecb56d0 / 26B131 0x2b5e8bae8): map
     * each section marker to its nearest downbeat, then snap to the four-bar phrase grid
     * anchored at the first phrase downbeat, keeping strictly increasing indices.
     */
    private fun phraseGridBoundaryBars(barsMs: List<Long>, sectionTimes: List<Double>): Set<Int> {
        if (barsMs.isEmpty() || sectionTimes.isEmpty()) return emptySet()
        val rawBars = sectionTimes.map { start ->
            var best = 0
            var bestDelta = Double.MAX_VALUE
            for (index in barsMs.indices) {
                val delta = abs(barsMs[index] / 1000.0 - start)
                if (delta < bestDelta) {
                    bestDelta = delta
                    best = index
                }
            }
            best
        }.sorted().distinct()
        val anchor = firstPhraseDownbeatBar(barsMs.size, rawBars) ?: return rawBars.toSet()
        val grid = (0 until barsMs.size).filter { it >= anchor && (it - anchor) % 4 == 0 }
        if (grid.isEmpty()) return rawBars.toSet()
        val snapped = ArrayList<Int>()
        for (raw in rawBars) {
            val time = barsMs[raw]
            var previous = -1
            var next = -1
            for (bar in grid) {
                if (barsMs[bar] <= time) previous = bar
                if (barsMs[bar] >= time) {
                    next = bar
                    break
                }
            }
            val chosen = when {
                previous < 0 -> next
                next < 0 -> previous
                (time - barsMs[previous]) < (barsMs[next] - time) - 1e-9 -> previous
                else -> next
            }
            if (chosen >= 0 && (snapped.isEmpty() || chosen > snapped.last())) snapped.add(chosen)
        }
        return snapped.toSet()
    }

    private fun firstPhraseDownbeatBar(barCount: Int, rawBars: List<Int>): Int? {
        if (rawBars.isEmpty()) return null
        var anchor: Int? = null
        var previous: Int? = null
        for (bar in rawBars) {
            if (anchor == null) anchor = bar
            if (previous != null && (bar - previous) % 4 == 0) {
                anchor = previous
                break
            }
            previous = bar
        }
        val first = anchor ?: return null
        val target = first % 4
        return (0 until barCount).firstOrNull { it % 4 == target }
    }
}
