package dev.amautomix.automix.integration

import dev.amautomix.automix.catalog.StyleCatalog
import dev.amautomix.automix.model.LoudnessSample
import dev.amautomix.automix.model.Tonality
import dev.amautomix.automix.model.TonalityMode
import dev.amautomix.automix.model.TonalityTonic
import dev.amautomix.automix.model.VocalActivityRegion
import dev.amautomix.automix.planner.StrategyFamily
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertFalse
import org.junit.jupiter.api.Assertions.assertNotNull
import org.junit.jupiter.api.Assertions.assertNull
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Assumptions.assumeTrue
import org.junit.jupiter.api.Test
import java.io.File
import kotlin.math.roundToLong

class ReferenceAdapterTest {
    private fun track(
        durationSec: Double,
        bpm: Double = 120.0,
        genres: Set<Int> = setOf(17),
        key: String? = "D minor",
        bpmBeginning: Double? = null,
        bpmEnding: Double? = null,
        sections: List<Double> = emptyList(),
        loudness: List<LoudnessSample> = emptyList(),
    ): ReferenceTrack {
        val beatMs = (60_000.0 / bpm).roundToLong()
        val barMs = beatMs * 4
        val endMs = (durationSec * 1000).roundToLong()
        val beats = ArrayList<Long>()
        var t = 0L
        while (t < endMs) { beats.add(t); t += beatMs }
        val bars = ArrayList<Long>()
        t = 0L
        while (t < endMs) { bars.add(t); t += barMs }
        return ReferenceTrack(
            durationSeconds = durationSec,
            beatsMs = beats,
            barsMs = bars,
            bpm = bpm,
            bpmBeginning = bpmBeginning,
            bpmEnding = bpmEnding,
            key = key,
            structureSections = sections,
            genres = genres,
            loudness = loudness,
        )
    }

    private fun curve(durationSec: Double, level: (Double) -> Float): List<LoudnessSample> {
        val frames = (durationSec / 0.02).toInt()
        return List(frames) { index -> LoudnessSample(level(index * 0.02).toDouble(), index * 0.02) }
    }

    @Test
    fun transitionInfoDerivesBarPhraseAndSectionSpans() {
        val info = ReferenceAdapter.transitionInfo(track(60.0))

        assertEquals(120, info.beats.size)
        assertEquals(30, info.downbeats.size)
        assertEquals(4, info.beatsPerBar)
        assertEquals(60.0, info.expectedStereoDuration, 1e-9)
        // no structure: sections every 8 bars (16 s), phrases every 8 bars, boundaries on bars 0/8/16/24
        assertEquals(4, info.sections.size)
        assertEquals(0.0, info.sections[0].startTime, 1e-9)
        assertEquals(16.0, info.sections[1].startTime, 1e-9)
        assertEquals(4, info.phrases.size)
        val boundaries = info.downbeats.filter { it.sectionBoundary }.map { it.barIndex }
        assertEquals(listOf(0, 8, 16, 24), boundaries)

        // StructuralFeatures section markers snap to the 4-bar phrase grid (nearest tie -> later)
        val snapped = ReferenceAdapter.transitionInfo(track(60.0, sections = listOf(10.0, 33.5)))
        val snappedBoundaries = snapped.downbeats.filter { it.sectionBoundary }.map { it.barIndex }
        assertEquals(listOf(5, 17), snappedBoundaries)
        assertEquals(2, snapped.sections.size)
        assertEquals(10.0, snapped.sections[0].startTime, 1e-9)
        assertEquals(33.5, snapped.sections[1].startTime, 1e-9)
    }

    @Test
    fun tempoSegmentsSplitWhenBeginningAndEndingTemposDiffer() {
        val steady = ReferenceAdapter.transitionInfo(track(60.0, bpmBeginning = 120.0, bpmEnding = 120.0))
        assertEquals(1, steady.tempoSegments.size)
        assertEquals(1, steady.beatStabilityMap.size)

        val drifting = ReferenceAdapter.transitionInfo(track(60.0, bpmBeginning = 118.0, bpmEnding = 122.0))
        assertEquals(2, drifting.tempoSegments.size)
        assertEquals(118.0, drifting.tempoSegments[0].bpm, 1e-9)
        assertEquals(122.0, drifting.tempoSegments[1].bpm, 1e-9)
        assertEquals(2, drifting.beatStabilityMap.size)
        assertEquals(30.0, drifting.beatStabilityMap[1].startTime, 1e-9)
    }

    @Test
    fun appleKeysParseIntoTheTonalityTag() {
        assertEquals(Tonality(TonalityTonic.D, TonalityMode.MINOR), ReferenceAdapter.tonalityOf("D minor"))
        assertEquals(Tonality(TonalityTonic.G_FLAT, TonalityMode.MAJOR), ReferenceAdapter.tonalityOf("F# major"))
        assertNull(ReferenceAdapter.tonalityOf("No Key"))
        // C major vs A minor is the relative pair (compatible), C major vs F# major is incompatible
        assertTrue(ReferenceAdapter.tonalityTag("C major", "A minor") > 0)
        assertTrue(ReferenceAdapter.tonalityTag("C major", "F# major") < 0)
        assertEquals(0, ReferenceAdapter.tonalityTag("C major", null))
    }

    @Test
    fun styleScalarsResolveAgainstTheRegionBeatGrid() {
        // style 16's outgoing region on 1468058171: 16 beats at 0.7068 s across 11.303 s -> 85 BPM
        val beats = (0 until 16).map { dev.amautomix.automix.model.Beat(time = 161.177 + it * 0.7068, index = it) }
        val info = dev.amautomix.automix.model.TransitionInfo(
            beats = beats,
            averageTempo = 84.4,
            beatsPerBar = 4,
        )
        assertEquals(85.0, StyleScalars.nativeRegionBpm(info, 161.177, 172.480, 84.4), 1e-6)
        assertEquals(84.4, StyleScalars.nativeRegionBpm(info, 5.0, 5.0, 84.4), 1e-6)
        assertEquals(60.0 / 85.0, StyleScalars.dynamicBeatLengthSec(85.0), 1e-9)
        assertEquals(0.5, StyleScalars.dynamicBeatLengthSec(120.0), 1e-9)
        // above 120 BPM the dynamic beat is the half-time beat (Hiphop Delay): 60 / (128 * 0.5)
        assertEquals(0.9375, StyleScalars.dynamicBeatLengthSec(128.0), 1e-9)
        // no beat grid in the region: derive the interval count from the average tempo
        val empty = dev.amautomix.automix.model.TransitionInfo(averageTempo = 84.4, beatsPerBar = 4)
        assertEquals(84.5, StyleScalars.nativeRegionBpm(empty, 0.0, 10.0, 84.4), 1e-6)
    }

    @Test
    fun danceGenresPlanADanceStyle() {
        val decision = ReferenceAdapter.plan(track(120.0), track(90.0), StyleCatalog.EMPTY)
        assertNotNull(decision)
        decision!!
        assertEquals(StrategyFamily.BEAT_MATCHED_DANCE, decision.family)
        assertTrue(decision.styleId == 17 || decision.styleId == 19, "style=" + decision.styleId)
        assertFalse(decision.deadAir)
        assertNull(decision.fallback)
        assertNull(decision.render) // EMPTY catalog carries no style programs
        assertEquals(1.0, decision.relationship, 1e-9)
        assertTrue(decision.outgoingEndRate in 0.5..2.0)
        assertTrue(decision.incomingStartRate in 0.5..2.0)
    }

    @Test
    fun genreMismatchRetriesTheGenreGateBypassedFilteredFamily() {
        // Soundtrack (16) is in no family's allowed set: the 27.2.1 genre gate matches nothing.
        val outgoing = track(120.0, genres = setOf(16))
        val incoming = track(90.0, genres = setOf(16))

        val retried = ReferenceAdapter.plan(outgoing, incoming, StyleCatalog.EMPTY)
        assertNotNull(retried)
        retried!!
        assertEquals(StrategyFamily.BEAT_MATCHED_FILTERED_CROSSFADE, retried.family)
        assertTrue(retried.styleId in setOf(8, 9, 12), "style=" + retried.styleId)
        assertTrue(retried.diagnostics.any { it == "genre-gate-bypass" })

        // With the retry disabled the pair takes the A1 fallback candidate instead.
        val fallback = ReferenceAdapter.plan(outgoing, incoming, StyleCatalog.EMPTY, enableGenreFallback = false)
        assertNotNull(fallback)
        fallback!!
        assertNull(fallback.family)
        assertEquals(1, fallback.styleId)
        assertEquals("constant-power cross-fade", fallback.styleName)
        assertNotNull(fallback.fallback)
        assertFalse(fallback.deadAir)
    }

    @Test
    fun quietEdgesChooseTheDeadAirGaplessCandidate() {
        // outgoing loud until 117 s then a quiet tail; incoming has a 1.5 s quiet head
        val outgoing = track(120.0, genres = setOf(16), loudness = curve(120.0) { seconds ->
            if (seconds < 117.0) -20f else -60f
        })
        val incoming = track(90.0, genres = setOf(16), loudness = curve(90.0) { seconds ->
            if (seconds < 1.5) -60f else -20f
        })

        val decision = ReferenceAdapter.plan(outgoing, incoming, StyleCatalog.EMPTY, enableGenreFallback = false)
        assertNotNull(decision)
        decision!!
        assertTrue(decision.deadAir)
        assertEquals(0, decision.styleId)
        assertEquals("Gapless", decision.styleName)
        assertNotNull(decision.fallback)
        assertEquals(116.98, decision.outgoingRegion.start, 0.02)
        assertEquals(1.5, decision.incomingRegion.start, 0.02)
        assertTrue(decision.diagnostics.any { it == "fallback-dead-air" })
    }

    @Test
    fun realCatalogRendersTheStyleProgram() {
        val file = File("../data/TransitionStyles.json")
        assumeTrue(file.isFile, "repo style data not reachable from the test working directory")
        val catalog = file.inputStream().use(StyleCatalog::load)

        // 1468058171 -> 1193701392 (Pop pair) picks style 16/20, the outgoing lane rides the
        // tempo with a rate ramp, and the style program has automation events.
        val outgoing = track(179.0, bpm = 84.4, genres = setOf(14), key = "C major")
        val incoming = track(234.0, bpm = 84.4, genres = setOf(14), key = "C major")
        val decision = ReferenceAdapter.plan(outgoing, incoming, catalog)
        assertNotNull(decision)
        decision!!
        assertEquals(StrategyFamily.BEAT_MATCHED_POP, decision.family)
        assertTrue(decision.styleId in setOf(16, 20), "style=" + decision.styleId)
        assertNotNull(decision.render)
        assertTrue(decision.render!!.events().isNotEmpty())
        assertEquals(decision.styleId, decision.render!!.styleId)
        assertTrue(decision.render!!.dualLaneMix.isNotEmpty())
    }

    @Test
    fun leadingVocalsReadTheIncomingVocalRegions() {
        val info = ReferenceAdapter.transitionInfo(track(60.0))
        val silent = track(60.0)
        assertFalse(ReferenceAdapter.leadingVocals(silent, info))
        val singing = track(60.0).copy(
            vocalRegions = listOf(VocalActivityRegion(start = 0.0, end = 6.0, strength = 3)),
        )
        assertTrue(ReferenceAdapter.leadingVocals(singing, info))
    }
}
