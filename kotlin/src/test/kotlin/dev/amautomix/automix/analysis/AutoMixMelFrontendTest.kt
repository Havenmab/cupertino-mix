package dev.amautomix.automix.analysis

import java.nio.ByteBuffer
import java.nio.ByteOrder
import kotlin.math.abs
import org.junit.jupiter.api.Assertions.assertEquals
import org.junit.jupiter.api.Assertions.assertTrue
import org.junit.jupiter.api.Assumptions.assumeTrue
import org.junit.jupiter.api.Test

/**
 * Pins the Kotlin mel front-end to the Python reference (model-conversion/mel_frontend.py) used to
 * calibrate it against the models' in-graph normalizer. The fixture is the first five seconds of a
 * real preview at 24 kHz, rendered by the Python front-end into a [frames, 256] dB matrix.
 */
class AutoMixMelFrontendTest {
    private fun floatsOrNull(name: String): FloatArray? {
        val stream = javaClass.classLoader!!.getResourceAsStream("automix/$name") ?: return null
        val bytes = stream.readBytes()
        val buffer = ByteBuffer.wrap(bytes).order(ByteOrder.LITTLE_ENDIAN)
        return FloatArray(bytes.size / 4) { buffer.float }
    }

    @Test
    fun matchesThePythonReference() {
        // The two fixtures are a 5 s excerpt of a real preview and the Python front-end's
        // [frames, 256] dB matrix; they are not shipped for the same reason the analysis sources
        // are not. Drop them into src/test/resources/automix/ to enable this pin.
        val audio = floatsOrNull("mel_audio_5s.f32")
        val expected = floatsOrNull("mel_expected_5s.f32")
        assumeTrue(audio != null && expected != null, "mel reference fixtures not shipped")
        audio!!
        expected!!

        val actual = AutoMixMelFrontend.mel(audio, 256)

        assertEquals(101 * 256, expected.size)
        assertEquals(expected.size, actual.size)
        var maxDiff = 0f
        var at = -1
        for (index in actual.indices) {
            val diff = abs(actual[index] - expected[index])
            if (diff > maxDiff) {
                maxDiff = diff
                at = index
            }
        }
        assertTrue(maxDiff < 0.05f, "max mel diff " + maxDiff + " at frame " + (at / 256) + " mel " + (at % 256))
        // the frame count mirrors the reference: 1 + samples / hop at 24 kHz
        assertEquals(101, AutoMixMelFrontend.frameCount(audio.size))
    }

    @Test
    fun resampleKeepsLengthAndEndpoints() {
        val input = FloatArray(44_100) { it / 44_100f }
        val output = AutoMixMelFrontend.resample(input, 44_100, 24_000)

        assertEquals(24_000, output.size)
        assertEquals(input.first(), output.first(), 1e-6f)
        assertEquals(input.last(), output.last(), 1e-4f)
    }
}
