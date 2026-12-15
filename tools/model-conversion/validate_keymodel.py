#!/usr/bin/env python3
"""Validate the converted KeyModel against Apple's own audio-analysis key.

Usage:  validate_keymodel.py <keymodel.onnx> <apple-key> <preview.f32> [<apple-key> <preview.f32> ...]

The preview is the 90 s iTunes audio preview decoded to mono 22.05 kHz float32 (raw PCM):
    ffmpeg -i preview.m4a -ac 1 -ar 22050 -f f32le -acodec pcm_f32le preview.f32
Apple's key for the same song comes from /v1/catalog/{sf}/songs/{id}/audio-analysis
(attributes.key.main.{tonic,mode}).

The model takes 30 s (661504 samples) per run; the script averages the per-frame key
distribution over every 15 s hop and prints the top three classes.
"""
import json
import sys

import numpy as np
import onnxruntime as ort

SAMPLE_RATE = 22050
WINDOW = 661504


def load_names():
    md = json.load(open(
        '/home/ubuntu/ios27.2/System/Library/Frameworks/MusicUnderstanding.framework/'
        'KeyModel.mlmodelc/metadata.json'))
    cfg = json.loads(md[0]['userDefinedMetadata']['configuration'])
    return cfg['keyClassNames']


def main():
    model = sys.argv[1]
    pairs = list(zip(sys.argv[2::2], sys.argv[3::2]))
    sess = ort.InferenceSession(model, providers=['CPUExecutionProvider'])
    names = load_names()
    for apple_key, path in pairs:
        audio = np.fromfile(path, dtype=np.float32)
        seconds = len(audio) / SAMPLE_RATE
        acc = np.zeros(len(names))
        runs = 0
        start = 0.0
        while start + 30.0 <= seconds + 0.01:
            chunk = audio[int(start * SAMPLE_RATE): int(start * SAMPLE_RATE) + WINDOW]
            out = sess.run(None, {'audio': chunk[None, :]})[0][0]
            acc += out.mean(axis=0)
            runs += 1
            start += 15.0
        mean = acc / max(1, runs)
        top = np.argsort(mean)[-3:][::-1]
        print('%-10s apple=%-9s model=%s' % (
            path.split('/')[-1], apple_key,
            ', '.join('%s=%.2f' % (names[i], mean[i]) for i in top)))


if __name__ == '__main__':
    main()
