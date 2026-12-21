#!/usr/bin/env python3
"""Generate a warm gentle background music bed for the birthday video."""
import math
import os
import wave

import numpy as np

BASE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(BASE, "audio", "music.wav")
SR = 44100
DUR = 58.0
N = int(SR * DUR)

BPM = 76.0
BEAT = 60.0 / BPM
BAR = 4 * BEAT

# I - V - vi - IV in C major: (bass midi, triad midis)
PROG = [
    (48, [60, 64, 67]),  # C
    (43, [59, 62, 67]),  # G
    (45, [57, 60, 64]),  # Am
    (41, [53, 57, 60]),  # F
]
ARP_PATTERN = [0, 1, 2, 1]


def midi(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


def add(buf, start, sig):
    i0 = int(round(start * SR))
    if i0 >= len(buf) or i0 + len(sig) <= 0:
        return
    j0 = max(0, -i0)
    i0 = max(0, i0)
    i1 = min(len(buf), i0 + len(sig) - j0)
    buf[i0:i1] += sig[j0 : j0 + (i1 - i0)]


def pluck(f, dur, vel, decay=0.30, harm=0.35):
    L = int(dur * SR)
    tt = np.arange(L) / SR
    sig = np.sin(2 * np.pi * f * tt) * np.exp(-tt / decay)
    sig += harm * np.sin(4 * np.pi * f * tt) * np.exp(-tt / (decay * 0.4))
    return sig * vel


mix = np.zeros(N, dtype=np.float64)

# --- pad + bass per bar ---
nbars = int(math.ceil(DUR / BAR))
for b in range(nbars):
    st = b * BAR
    if st >= DUR:
        break
    bass, triad = PROG[b % 4]
    seg_len = int((BAR + 0.9) * SR)
    tt = np.arange(seg_len) / SR
    env = np.clip(np.minimum(tt / 0.7, 1.0) * np.minimum((seg_len / SR - tt) / 0.8, 1.0), 0, 1)
    seg = np.zeros(seg_len)
    for m in triad:
        f = midi(m)
        seg += 0.050 * np.sin(2 * np.pi * f * tt + np.random.RandomState(m).rand() * 0.5) * env
        seg += 0.016 * np.sin(4 * np.pi * f * tt) * env
    fb = midi(bass)
    env_b = np.clip(np.minimum(tt / 0.04, 1.0), 0, 1) * np.exp(-tt / 2.4)
    seg += 0.11 * np.sin(2 * np.pi * fb * tt) * env_b
    add(mix, st, seg)

# --- arpeggio (eighth notes) ---
step = BEAT / 2.0
nsteps = int(math.ceil(DUR / step))
for i in range(nsteps):
    st = i * step
    if st >= DUR:
        break
    bass, triad = PROG[(i // 8) % 4]
    m = triad[ARP_PATTERN[i % 4]] + 12
    vel = 0.085 if i % 2 == 0 else 0.062
    add(mix, st, pluck(midi(m), 0.75, vel, decay=0.30))

# --- sparkling bells after the collage scene starts ---
k = 0
st = 36.0
while st < DUR - 1.0:
    _, triad = PROG[int(st / BAR) % 4]
    m = triad[k % 3] + 24
    L = int(1.4 * SR)
    tt = np.arange(L) / SR
    f = midi(m)
    bell = np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.55)
    bell += 0.3 * np.sin(6 * np.pi * f * tt) * np.exp(-tt / 0.25)
    add(mix, st, bell * 0.055)
    st += 2 * BEAT
    k += 1

# --- reverb (synthetic impulse response via FFT convolution) ---
rng = np.random.RandomState(7)
ir_len = int(1.2 * SR)
ir = rng.randn(ir_len) * np.exp(-np.arange(ir_len) / (0.40 * SR))
ir /= np.sqrt(np.sum(ir**2)) * 3.0
nfft = 1
while nfft < N + ir_len:
    nfft *= 2
wet = np.fft.irfft(np.fft.rfft(mix, nfft) * np.fft.rfft(ir, nfft))[:N]
out = mix * 0.9 + wet * 0.45

# fades
t = np.arange(N) / SR
fade = np.clip(t / 1.5, 0, 1) * np.clip((DUR - t) / 2.0, 0, 1)
out *= fade

peak = np.max(np.abs(out)) + 1e-9
out = out / peak * 0.72

pcm = (np.clip(out, -1, 1) * 32767).astype(np.int16)
stereo = np.stack([pcm, pcm], axis=1)
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes(stereo.tobytes())
print("wrote", OUT, f"{DUR}s")
