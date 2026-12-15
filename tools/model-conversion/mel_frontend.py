#!/usr/bin/env python3
"""Feature front-end for the MusicUnderstanding models.

Parameters come from each model's metadata.json (userDefinedMetadata.configuration):

  StructuralFeaturesModel : 24 kHz mono, mel window 2048 / hop 1200, 256 filters,
                            fmin 27.5, fmax 12000, predictionResolution 0.05 s
  InstrumentActivityModel : 24 kHz mono, mel window 2048 / hop 1200, 128 filters,
                            fmin 27.5, fmax 12000
  DownbeatTracker         : 44.1 kHz mono, fft 1024, 100 fps, 128 mel bins,
                            fmin 27.5, fmax 16000 (+3 conditioning columns -> 131)
  KeyModel                : raw 22.05 kHz mono waveform, 30 s = 661504 samples

The in-graph normalizer of the structural model subtracts a running mean whose values
sit between -50 and -20 and multiplies by 1/std (0.07..9.4), so the front-end must emit
log-mel in dB (10*log10(power)); the clip at -50 happens inside the model.
"""
import numpy as np


def resample_linear(x, sr_in, sr_out):
    n_out = int(round(len(x) * sr_out / sr_in))
    if sr_in == sr_out:
        return x
    xp = np.arange(len(x), dtype=np.float64) * (sr_out / sr_in)
    idx = np.arange(n_out, dtype=np.float64)
    return np.interp(idx, xp, x).astype(np.float32)


def _hann_periodic(n):
    return 0.5 - 0.5 * np.cos(2.0 * np.pi * np.arange(n) / n)


def mel_filterbank(sr, n_fft, n_mels, fmin, fmax, htk=True):
    def hz_to_mel(f):
        if htk:
            return 2595.0 * np.log10(1.0 + f / 700.0)
        return 1000.0 * np.log(1.0 + f / 700.0)

    def mel_to_hz(m):
        if htk:
            return 700.0 * (10.0 ** (m / 2595.0) - 1.0)
        return 700.0 * (np.exp(m / 1000.0) - 1.0)

    mels = np.linspace(hz_to_mel(fmin), hz_to_mel(fmax), n_mels + 2)
    hz = mel_to_hz(mels)
    bins = np.floor((n_fft + 1) * hz / sr).astype(int)
    fb = np.zeros((n_mels, n_fft // 2 + 1), dtype=np.float32)
    for i in range(n_mels):
        l, c, r = bins[i], bins[i + 1], bins[i + 2]
        if c <= l:
            c = l + 1
        if r <= c:
            r = c + 1
        for j in range(l, min(c, n_fft // 2 + 1)):
            fb[i, j] = (j - l) / max(1, c - l)
        for j in range(c, min(r, n_fft // 2 + 1)):
            fb[i, j] = (r - j) / max(1, r - c)
    return fb


def stft_power(x, n_fft, hop, center=True):
    win = _hann_periodic(n_fft)
    if center:
        pad = n_fft // 2
        x = np.pad(x, (pad, pad), mode='reflect')
    frames = 1 + (len(x) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(frames)[:, None]
    seg = x[idx] * win[None, :]
    # The MusicUnderstanding front-end normalises the FFT (power ~ |rfft|^2 / n_fft): the model's
    # in-graph running mean sits around -30 dB and its clamp floor at -50 dB, which matches this
    # scaling (10*log10(n_fft) = 33.1 dB lower than an unnormalised rfft power).
    spec = np.fft.rfft(seg, n=n_fft, axis=1) / np.sqrt(n_fft)
    return (np.abs(spec) ** 2).astype(np.float32)


def log_mel(audio, sr_in, sr=24000, n_mels=256, fmin=27.5, fmax=12000.0,
            n_fft=2048, hop=1200, log_scale='db'):
    """audio (mono) -> float32 array shaped [1, frames, n_mels, 1] for the CoreML-ish graph."""
    x = np.asarray(audio, dtype=np.float32)
    if sr_in != sr:
        x = resample_linear(x, sr_in, sr)
    power = stft_power(x, n_fft, hop)
    fb = mel_filterbank(sr, n_fft, n_mels, fmin, fmax)
    mel = power @ fb.T
    if log_scale == 'db':
        out = 10.0 * np.log10(np.maximum(mel, 1e-10))
    else:
        out = np.log(np.maximum(mel, 1e-10))
    return out[None, :, :, None].astype(np.float32)


def syllable_synth(seconds=60.0, sr=24000, bpm=120.0):
    """A crude click track + sustained chord, enough to exercise the pipelines."""
    n = int(seconds * sr)
    t = np.arange(n) / sr
    x = 0.15 * np.sin(2 * np.pi * 220.0 * t) + 0.1 * np.sin(2 * np.pi * 330.0 * t)
    beat = 60.0 / bpm
    for k in range(int(seconds / beat)):
        i = int(k * beat * sr)
        L = int(0.04 * sr)
        if i + L < n:
            env = np.exp(-np.arange(L) / (0.008 * sr))
            x[i:i + L] += 0.6 * np.sin(2 * np.pi * 1000.0 * np.arange(L) / sr) * env
    return x.astype(np.float32)
