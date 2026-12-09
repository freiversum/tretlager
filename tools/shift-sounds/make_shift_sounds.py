#!/usr/bin/env python3
"""Generate the shift sounds in tretlager/data/sounds/ from a recording of a Shimano Di2.

The sounds are synthesised, not cut from the recording: the script measures the recording
(spectral envelope of the two clicks of a shift, spectrum and whine of the derailleur motor
between them) and fills that with fresh noise and tones, plus a light chain rattle.

Recording used (2026-12-09, phone, not in the repo): rear derailleur without pedalling, shifts
one by one and a few multi-shifts. Two kinds of shift: "A" (quieter, steady motor whine at
2.75 kHz) is a shift to a harder gear, "B" (louder, brighter, whine falling from 1.0 to 0.9 kHz)
to an easier one. The click times below belong to that recording.

    python3 tools/shift-sounds/make_shift_sounds.py recording.m4a tretlager/data/sounds

Needs numpy and ffmpeg (for m4a).
"""
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

SR = 48000
N, HOP = 512, 128
WIN = np.hanning(N)



def load(p):
    w = wave.open(p)
    return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32768


def stft(x):
    frames = [x[i:i + N] * WIN for i in range(0, len(x) - N, HOP)]
    return np.array([np.fft.rfft(f) for f in frames])


def istft(S, length):
    out = np.zeros(length + N)
    norm = np.zeros(length + N)
    for k, spec in enumerate(S):
        out[k * HOP:k * HOP + N] += np.fft.irfft(spec, N) * WIN
        norm[k * HOP:k * HOP + N] += WIN ** 2
    return out[:length] / np.maximum(norm[:length], 1e-3)


def onset(x, t):
    s = x[int((t - 0.03) * SR):int((t + 0.05) * SR)]
    e = np.convolve(np.abs(s), np.ones(24), "same")
    return (t - 0.03) + np.argmax(e > e.max() * 0.3) / SR





def rattle(length, seed, level):
    """Chain settling on the cog: a few tiny, irregular metallic ticks."""
    rng = np.random.default_rng(seed)
    y = np.zeros(length)
    t = 0.05
    while t < length / SR - 0.03:
        i = int(t * SR)
        n = int(SR * 0.006)
        tick = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * 0.0012))
        tick = np.convolve(tick, [1, -0.9], "same")  # thin out the lows
        y[i:i + n] += tick * rng.uniform(0.2, 1) * np.exp(-t / 0.15)
        t += rng.uniform(0.03, 0.09)
    return y / max(1e-9, np.abs(y).max()) * level


def save(path, y):
    pcm = (np.clip(y, -1, 1) * 32767).astype("<i2")
    with wave.open(path, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())



PAIRS = {"A": [(2.896, 3.116), (5.497, 5.705), (13.223, 13.390), (15.274, 15.439)],
         "B": [(4.397, 4.582), (12.256, 12.419), (14.379, 14.541)]}
WHINE = {"A": [(2755, 2760, 1.0), (1100, 1100, 0.25)], "B": [(1015, 930, 1.0), (2030, 1860, 0.3)]}
BUZZ = {"A": 22, "B": 46}
NF = 2048
FR = np.fft.rfftfreq(NF, 1/SR)

def pspec(s):
    fr = [np.abs(np.fft.rfft(s[i:i+NF]*np.hanning(NF)))**2 for i in range(0, len(s)-NF+1, NF//8)]
    return np.mean(fr, 0)


def click_env(t, span):
    t0 = onset(x, t)
    return np.abs(stft(x[int((t0-0.004)*SR):int((t0-0.004+span)*SR)]))

def click(kind, which, span, seed):
    ts = [p[which] for p in PAIRS[kind]]
    e = np.sqrt(np.mean([click_env(t, span)**2 for t in ts], 0))
    e = np.maximum(e - FLOOR, 0)
    tt = np.arange(e.shape[0])[:, None]*HOP/SR
    e = e*np.exp(-np.maximum(tt-0.006, 0)/(0.018 if which == 0 else 0.06))  # leave the whirr to the motor layer
    rng = np.random.default_rng(seed)
    y = istft(e*np.exp(2j*np.pi*rng.random(e.shape)), e.shape[0]*HOP + N)
    n = int(0.0015*SR)
    burst = rng.standard_normal(n)*np.linspace(1, 0, n)**2
    burst = np.convolve(burst, [1, -0.6], "same")
    y[int(0.004*SR):int(0.004*SR)+n] += burst/np.abs(burst).max()*np.abs(y).max()
    return y/np.abs(y).max()

def motor(kind, dur, seed):
    rng = np.random.default_rng(seed)
    n = int(dur*SR); t = np.arange(n)/SR
    noise = rng.standard_normal(n)
    shape = np.interp(np.fft.rfftfreq(n, 1/SR), FR, MOTOR[kind])
    y = np.fft.irfft(np.fft.rfft(noise)*shape, n); y /= np.sqrt(np.mean(y**2))
    y *= 1 + 0.35*np.sin(2*np.pi*BUZZ[kind]*t + rng.uniform(0, 6))  # gear-train buzz
    tone = np.zeros(n)
    for f0, f1, a in WHINE[kind]:
        f = f0 + (f1-f0)*t/dur
        tone += a*np.sin(2*np.pi*np.cumsum(f)/SR)
    y = y + 0.8*tone/np.sqrt(np.mean(tone**2))*0.5
    env = np.minimum(1, t/0.008)*np.minimum(1, (dur-t)/0.006)*(0.85 + 0.15*np.sin(np.pi*t/dur))
    return y*np.clip(env, 0, 1)

GAP = 0.17

def shift(kind, motor_db, seed):
    c1 = click(kind, 0, 0.06, seed); c2 = click(kind, 1, 0.30, seed+1)
    m = motor(kind, GAP, seed+2)
    m = m/np.sqrt(np.mean(m**2))*10**(motor_db/20)
    L = int(GAP*SR) + len(c2); y = np.zeros(L)
    y[:len(c1)] += c1
    s = int(0.004*SR); y[s:s+len(m)] += m
    y[int(GAP*SR):] += c2*(0.9 if kind == "A" else 1.0)
    return y

def render(kind, motor_db, count, chain=0.04, gap=0.30):
    parts = [shift(kind, motor_db, 10*i) for i in range(count)]
    y = np.zeros(int(gap*SR*(count-1)) + len(parts[0]))
    for i, p in enumerate(parts):
        s = int(gap*SR*i); y[s:s+len(p)] += p*0.95**i
    y = y/np.abs(y).max()
    y += rattle(len(y), count, chain)
    y = y/np.abs(y).max()*(0.6 if kind == "A" else 0.7)
    f = int(0.02*SR); y[-f:] *= np.linspace(1, 0, f)
    return y


def decode(path: str) -> np.ndarray:
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "rec.wav"
        subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", path, "-ac", "1", "-ar", str(SR), str(wav)], check=True)
        return load(str(wav))


MOTOR_DB = -17  # motor RMS against the click peak; "medium", chosen by ear on 2026-12-09
KIND = {"up": "A", "down": "B"}

if __name__ == "__main__":
    x = decode(sys.argv[1])
    out = Path(sys.argv[2]); out.mkdir(parents=True, exist_ok=True)
    room = x[int(9.9*SR):int(11.1*SR)]  # a quiet second between two shifts
    ROOM = pspec(room)
    MOTOR = {k: np.sqrt(np.maximum(np.mean([pspec(x[int((a+0.03)*SR):int((b-0.005)*SR)]) for a, b in v], 0) - ROOM, 0))
             for k, v in PAIRS.items()}
    FLOOR = np.median(np.abs(stft(room)), axis=0)
    for direction, kind in KIND.items():
        for count in (1, 3):
            save(str(out / f"shift-{direction}-{count}.wav"), render(kind, MOTOR_DB, count))
