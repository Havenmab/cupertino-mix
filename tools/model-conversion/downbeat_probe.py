#!/usr/bin/env python3
"""DownbeatTracker (MusicUnderstanding) 44.1 kHz feature front-end + ONNX probe.

Reproducible companion to downbeattracker-dig.md.

Model: MusicUnderstanding.framework/DownbeatTracker.mlmodelc
  input  [1, 4096, 131]  = 4096 frames x (128 mel + 3 conditioning)
  outputs output_beats/output_downbeats/output_beats_no_downbeats [1,4096] (sigmoid),
          output_tempo [1,4096,251], output_bpb [1,4096,13] (linear / logits)

Usage:
  PYTHONPATH=/tmp/pylibs python3 model-conversion/downbeat_probe.py --audio x.f32 \
      --norm db --cond zero --order mel_cond --out-prefix /tmp/out/x
  (audio = raw mono float32 little-endian at 44.1 kHz, e.g. ffmpeg -ac 1 -ar 44100 -f f32le)

The exact front-end (window/scale/normalisation/conditioning) is under investigation;
all knobs are exposed so the ablations in the report can be re-run.
"""
import argparse
import sys
import numpy as np

# ----------------------------------------------------------------------------- mel front-end

def hann_periodic(n):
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


def stft_power(x, n_fft=1024, hop=441, center=True):
    win = hann_periodic(n_fft).astype(np.float32)
    if center:
        x = np.pad(x, (n_fft // 2, n_fft // 2), mode='reflect')
    frames = 1 + (len(x) - n_fft) // hop
    idx = np.arange(n_fft)[None, :] + hop * np.arange(frames)[:, None]
    seg = x[idx] * win[None, :]
    spec = np.fft.rfft(seg, n=n_fft, axis=1) / np.sqrt(n_fft)
    return (np.abs(spec) ** 2).astype(np.float32)


def mel_downbeat(audio, sr=44100, n_fft=1024, hop=441, n_mels=128,
                 fmin=27.5, fmax=16000.0, center=True, htk=True):
    """audio (mono float32 @44.1k) -> log-mel in dB, shape [T, 128]."""
    x = np.asarray(audio, dtype=np.float32)
    power = stft_power(x, n_fft, hop, center=center)
    fb = mel_filterbank(sr, n_fft, n_mels, fmin, fmax, htk=htk)
    mel = power @ fb.T
    return (10.0 * np.log10(np.maximum(mel, 1e-10))).astype(np.float32)


# ----------------------------------------------------------------------------- model I/O

def fit_frames(arr, seq=4096):
    """Pad/crop [T, C] to [seq, C] with zeros (Apple audio provider zero padding)."""
    t, c = arr.shape
    out = np.zeros((seq, c), dtype=np.float32)
    n = min(t, seq)
    out[:n] = arr[:n]
    return out


def make_conditioning(kind, seq=4096, n=3, seed=0):
    rng = np.random.default_rng(seed)
    if kind == 'zero':
        return np.zeros((seq, n), dtype=np.float32)
    if kind == 'one':
        return np.ones((seq, n), dtype=np.float32)
    if kind == 'negone':
        return -np.ones((seq, n), dtype=np.float32)
    if kind == 'rand':
        return rng.standard_normal((seq, n)).astype(np.float32)
    if kind == 'ramp':
        t = np.linspace(0, 1, seq, dtype=np.float32)[:, None]
        return np.repeat(t, n, axis=1)
    raise ValueError(kind)


def build_input(mel_db, cond, order='mel_cond', norm='db', clip=None, scale=None):
    """Combine [T,128] log-mel with [T,3] conditioning into the [1,4096,131] tensor.

    norm:
      db      raw dB values (10*log10(power/n_fft))
      db_clip clamp then optionally affine
      norm01  (x - lo)/(hi - lo) with lo/hi from clip=(lo,hi)
      zscore  (x - mean)/std over the whole window
      ln      natural log of power (mel_db * ln(10)/10)
    """
    m = np.asarray(mel_db, dtype=np.float32)
    if norm == 'ln':
        m = m * (np.log(10.0) / 10.0)
    elif norm == 'db_clip':
        lo, hi = clip
        m = np.clip(m, lo, hi)
    elif norm == 'norm01':
        lo, hi = clip
        m = (np.clip(m, lo, hi) - lo) / (hi - lo)
    elif norm == 'zscore':
        m = (m - m.mean()) / (m.std() + 1e-6)
    elif norm != 'db':
        raise ValueError(norm)
    if scale is not None:
        m = m * scale
    m = fit_frames(m)
    c = fit_frames(np.asarray(cond, dtype=np.float32))
    x = np.concatenate([m, c], axis=1) if order == 'mel_cond' else np.concatenate([c, m], axis=1)
    return x[None, :, :].astype(np.float32)


def run_model(onnx_path, x):
    import onnxruntime as ort
    sess = ort.InferenceSession(onnx_path, providers=['CPUExecutionProvider'])
    outs = sess.run(None, {sess.get_inputs()[0].name: x})
    names = [o.name for o in sess.get_outputs()]
    return dict(zip(names, outs))


# ----------------------------------------------------------------------------- light analysis

def peaks(act, thresh=0.3, min_dist=10):
    a = np.asarray(act, dtype=np.float32)
    idx = []
    last = -10 ** 9
    for i in range(1, len(a) - 1):
        if a[i] >= thresh and a[i] >= a[i - 1] and a[i] > a[i + 1] and i - last >= min_dist:
            idx.append(i)
            last = i
    return np.array(idx), a


def summarize(outs, bpm_hint=None):
    res = {}
    for k in ('output_beats', 'output_downbeats', 'output_beats_no_downbeats'):
        a = np.asarray(outs[k]).reshape(-1)
        res[k] = dict(max=float(a.max()), mean=float(a.mean()), p99=float(np.percentile(a, 99)))
    tempo = np.asarray(outs['output_tempo'])[0]
    bpb = np.asarray(outs['output_bpb'])[0]
    res['tempo_argmax_mode'] = int(np.bincount(tempo.argmax(1)).argmax())
    res['tempo_argmax_mode_frac'] = float(np.bincount(tempo.argmax(1)).max() / len(tempo))
    res['tempo_top_mean'] = int(tempo.mean(0).argmax())
    res['bpb_argmax_mode'] = int(np.bincount(bpb.argmax(1)).argmax())
    res['bpb_argmax_mode_frac'] = float(np.bincount(bpb.argmax(1)).max() / len(bpb))
    res['bpb_mean'] = np.round(bpb.mean(0), 3).tolist()
    res['tempo_mean_top5'] = np.round(tempo.mean(0), 3).argsort()[-5:][::-1].tolist()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--audio', required=True, help='raw f32le mono 44.1k')
    ap.add_argument('--onnx', default='model-conversion/out_DownbeatTracker.onnx')
    ap.add_argument('--norm', default='db', choices=['db', 'db_clip', 'norm01', 'zscore', 'ln'])
    ap.add_argument('--clip', default='-80,0')
    ap.add_argument('--scale', type=float, default=None)
    ap.add_argument('--cond', default='zero')
    ap.add_argument('--cond-kind', default='zero')
    ap.add_argument('--order', default='mel_cond', choices=['mel_cond', 'cond_mel'])
    ap.add_argument('--center', type=int, default=1)
    ap.add_argument('--htk', type=int, default=1)
    ap.add_argument('--out-prefix', default='')
    args = ap.parse_args()

    audio = np.fromfile(args.audio, dtype=np.float32)
    mel = mel_downbeat(audio, center=bool(args.center), htk=bool(args.htk))
    cond = make_conditioning(args.cond_kind)
    lo, hi = (float(v) for v in args.clip.split(','))
    x = build_input(mel, cond, order=args.order, norm=args.norm, clip=(lo, hi), scale=args.scale)
    outs = run_model(args.onnx, x)
    s = summarize(outs)
    for k, v in s.items():
        print(k, '=', v)
    if args.out_prefix:
        import json
        np.savez(args.out_prefix + '.npz', beats=outs['output_beats'], downbeats=outs['output_downbeats'],
                 beats_nd=outs['output_beats_no_downbeats'], tempo=outs['output_tempo'], bpb=outs['output_bpb'])
        json.dump(s, open(args.out_prefix + '.json', 'w'), indent=1)


if __name__ == '__main__':
    main()
