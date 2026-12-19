#!/usr/bin/env python3
"""Builds the city background music: calm lofi loops with an old-handheld flavour.

Everything is synthesized here from numbers (no samples), and the tunes are our own. Each track is a score of
chords, a bass line, a lead melody and a drum groove; the renderer plays them with a few small instruments
(a soft electric piano, a round bass, a square-wave lead, a music box, a quiet drum kit) and then gives the mix
its lofi finish: a warm low-pass, a little tape wobble, vinyl crackle and a small room.
Output is the same on every run.

    cd assets/tools && python3 build_music.py out_dir [track ...]   # writes out_dir/<track>.wav
    python3 build_music.py out_dir --clean                         # the same tracks without the lofi finish

The game plays the tracks listed in assets/music/city/tracks.json, as 96 kbps mp3:
    for f in out_dir/*.wav; do ffmpeg -i $f -b:a 96k ../music/city/$(basename ${f%.wav}).mp3; done
"""
import os, sys, wave
import numpy as np

RATE = 44100

# ---------------------------------------------------------------- notes and chords

def hz(note):
    names = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    n = names[note[0]]; i = 1
    while note[i] in '#b': n += 1 if note[i] == '#' else -1; i += 1
    return 440.0 * 2 ** ((n + 12 * (int(note[i:]) + 1) - 69) / 12)

def midi(note):
    return int(round(69 + 12 * np.log2(hz(note) / 440.0)))

def mhz(m):
    return 440.0 * 2 ** ((m - 69) / 12)

# ---------------------------------------------------------------- filters (whole-buffer, in the frequency domain)

def spectral(x, resp):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(X * resp(f), len(x))

def lowpass(x, fc, order=2):
    return spectral(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order)))

def highpass(x, fc, order=2):
    return spectral(x, lambda f: 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** (2 * order)))

def bandpass(x, lo, hi):
    return highpass(lowpass(x, hi), lo)

def convolve(x, ir):
    n = len(x) + len(ir)
    m = 1 << (n - 1).bit_length()
    return np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m)[:len(x)]

# ---------------------------------------------------------------- instruments (each returns a mono note)

def fade(n, a, r):
    e = np.ones(n)
    a, r = min(a, n), min(r, n)
    if a: e[:a] = np.linspace(0, 1, a) ** 2
    if r: e[-r:] *= np.linspace(1, 0, r) ** 2
    return e

def epiano(f, dur, vel, rng):
    """Soft electric piano: a sine with a gentle bell on the attack that fades into a round tone."""
    n = int((dur + 0.6) * RATE); t = np.arange(n) / RATE
    det = 1 + rng.uniform(-0.0012, 0.0012)
    idx = 1.1 * np.exp(-t * 5) + 0.12
    w = np.sin(2 * np.pi * f * det * t + idx * np.sin(2 * np.pi * f * t))
    w += 0.18 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 2.5)
    w += 0.05 * np.sin(2 * np.pi * 7.02 * f * t) * np.exp(-t * 30)          # the soft "tine" at the start
    hold = np.exp(-t / 2.2)
    rel = np.where(t > dur, np.exp(-(t - dur) / 0.18), 1.0)
    return w * hold * rel * fade(n, int(0.004 * RATE), int(0.05 * RATE)) * vel

def musicbox(f, dur, vel, rng):
    """Music box: a bright pluck with a slightly sharp upper partial, ringing out."""
    n = int((dur + 1.4) * RATE); t = np.arange(n) / RATE
    w = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 4.01 * f * t) * np.exp(-t * 6) + 0.12 * np.sin(2 * np.pi * 2 * f * t)
    return w * np.exp(-t / 0.75) * fade(n, int(0.002 * RATE), int(0.08 * RATE)) * vel

def pulse_lead(f, dur, vel, rng, duty=0.5, vib_delay=0.32):
    """The handheld voice: a square wave rounded with a triangle, and a slow vibrato that comes in late."""
    n = int((dur + 0.25) * RATE); t = np.arange(n) / RATE
    vib = 2 ** (0.12 / 12 * np.sin(2 * np.pi * 5.0 * t) * np.clip((t - vib_delay) / 0.35, 0, 1))
    ph = np.cumsum(f * vib) / RATE
    w = 0.5 * (np.where((ph % 1) < duty, 1.0, -1.0) - (2 * duty - 1)) + 0.7 * (1 - 4 * np.abs((ph % 1) - 0.5))
    e = np.where(t < dur, 1 - 0.25 * np.clip(t / 1.2, 0, 1), (1 - 0.25 * min(dur / 1.2, 1)) * np.exp(-(t - dur) / 0.07))
    return w * e * fade(n, int(0.012 * RATE), int(0.04 * RATE)) * vel

def soft_lead(f, dur, vel, rng):
    """A rounder lead for night: triangle with a breath of square, and the same late vibrato."""
    n = int((dur + 0.35) * RATE); t = np.arange(n) / RATE
    vib = 2 ** (0.15 / 12 * np.sin(2 * np.pi * 4.6 * t) * np.clip((t - 0.3) / 0.4, 0, 1))
    ph = np.cumsum(f * vib) / RATE
    tri = 1 - 4 * np.abs((ph % 1) - 0.5)
    sq = np.where((ph % 1) < 0.5, 1.0, -1.0)
    w = np.round((0.8 * tri + 0.2 * sq) * 7.5) / 7.5                          # stepped like a wave-table channel
    e = np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.12))
    return w * e * fade(n, int(0.03 * RATE), int(0.06 * RATE)) * vel

def bass(f, dur, vel, rng):
    """Round bass: sine plus a little second harmonic, with a soft pluck."""
    n = int((dur + 0.15) * RATE); t = np.arange(n) / RATE
    w = np.sin(2 * np.pi * f * t) + 0.22 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 4) + 0.08 * np.sin(2 * np.pi * 3 * f * t) * np.exp(-t * 9)
    e = np.exp(-t / 1.4) * np.where(t > dur, np.exp(-(t - dur) / 0.05), 1.0)
    return np.tanh(1.4 * w) / np.tanh(1.4) * e * fade(n, int(0.006 * RATE), int(0.03 * RATE)) * vel

def kick(vel, rng):
    n = int(0.45 * RATE); t = np.arange(n) / RATE
    f = 48 + 70 * np.exp(-t * 28)
    w = np.sin(2 * np.pi * np.cumsum(f) / RATE)
    return np.tanh(2.2 * w * np.exp(-t * 7.5)) * vel

def snare(vel, rng, brush=False):
    n = int(0.35 * RATE); t = np.arange(n) / RATE
    noise = rng.standard_normal(n)
    if brush:
        body = bandpass(noise, 900, 5200) * np.exp(-t * 11) * fade(n, int(0.012 * RATE), 0)
        return body * vel * 0.9
    body = bandpass(noise, 1200, 6000) * np.exp(-t * 18)
    tone = np.sin(2 * np.pi * 185 * t) * np.exp(-t * 30) * 0.6
    return (body + tone) * vel

def hat(vel, rng, open_=False):
    n = int((0.25 if open_ else 0.07) * RATE); t = np.arange(n) / RATE
    noise = highpass(rng.standard_normal(n), 6500)
    return noise * np.exp(-t * (14 if open_ else 70)) * vel

def shaker(vel, rng):
    n = int(0.09 * RATE); t = np.arange(n) / RATE
    return bandpass(rng.standard_normal(n), 3500, 9000) * np.sin(np.pi * np.clip(t / 0.09, 0, 1)) ** 2 * vel

def _vib(t, depth, rate, delay):
    return 2 ** (depth / 12 * np.sin(2 * np.pi * rate * t) * np.clip((t - delay) / 0.35, 0, 1))

def ocarina(f, dur, vel, rng):
    """Ocarina: almost a pure tone, a hint of the third harmonic, a breathy start and a late vibrato."""
    n = int((dur + 0.2) * RATE); t = np.arange(n) / RATE
    ph = 2 * np.pi * np.cumsum(f * _vib(t, 0.14, 5.4, 0.3)) / RATE
    w = np.sin(ph) + 0.06 * np.sin(3 * ph) + 0.03 * np.sin(2 * ph)
    breath = bandpass(rng.standard_normal(n), f * 0.8, f * 3) * 0.12 * np.exp(-t * 9)
    e = np.where(t < dur, 1 - 0.15 * np.clip(t / 1.5, 0, 1), 0.85 * np.exp(-(t - dur) / 0.06))
    return (w + breath) * e * fade(n, int(0.035 * RATE), int(0.04 * RATE)) * vel

def flute(f, dur, vel, rng):
    """Flute: soft tone with a little second harmonic and some air in it."""
    n = int((dur + 0.2) * RATE); t = np.arange(n) / RATE
    ph = 2 * np.pi * np.cumsum(f * _vib(t, 0.16, 5.0, 0.25)) / RATE
    w = np.sin(ph) + 0.18 * np.sin(2 * ph) + 0.05 * np.sin(3 * ph)
    air = bandpass(rng.standard_normal(n), f, f * 4) * (0.05 + 0.1 * np.exp(-t * 12))
    e = np.where(t < dur, 1.0, np.exp(-(t - dur) / 0.07))
    return (w + air) * e * fade(n, int(0.03 * RATE), int(0.04 * RATE)) * vel

def marimba(f, dur, vel, rng):
    """Marimba: a warm wooden bar, its bright fourth partial dying fast, with a soft mallet knock."""
    n = int((min(dur, 0.9) + 0.6) * RATE); t = np.arange(n) / RATE
    w = np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 3.93 * f * t) * np.exp(-t * 22) + 0.1 * np.sin(2 * np.pi * 9.2 * f * t) * np.exp(-t * 60)
    return w * np.exp(-t / (0.55 if f < 400 else 0.38)) * fade(n, int(0.0015 * RATE), int(0.05 * RATE)) * vel

def harp(f, dur, vel, rng):
    """Harp: a plucked string, its higher harmonics fading first."""
    n = int((dur + 1.2) * RATE); t = np.arange(n) / RATE
    w = sum(np.sin(2 * np.pi * k * f * (1 + 0.0004 * k * k) * t) / k ** 1.4 * np.exp(-t * (0.9 + 1.1 * k)) for k in range(1, 7))
    return w * fade(n, int(0.002 * RATE), int(0.08 * RATE)) * vel

def clarinet(f, dur, vel, rng):
    """Clarinet: the hollow, odd-harmonic reed tone, a soft swell and a late vibrato."""
    n = int((dur + 0.25) * RATE); t = np.arange(n) / RATE
    ph = 2 * np.pi * np.cumsum(f * _vib(t, 0.1, 4.8, 0.4)) / RATE
    w = np.sin(ph) + 0.38 * np.sin(3 * ph) + 0.16 * np.sin(5 * ph) + 0.07 * np.sin(7 * ph)
    e = np.where(t < dur, np.clip(t / 0.08, 0, 1) * (1 - 0.1 * np.clip(t / 2, 0, 1)), 0.9 * np.exp(-(t - dur) / 0.09))
    return w * e * fade(n, int(0.01 * RATE), int(0.05 * RATE)) * vel

def strings(f, dur, vel, rng):
    """A soft string section: three slightly detuned voices swelling in and out."""
    n = int((dur + 0.6) * RATE); t = np.arange(n) / RATE
    w = 0
    for d in (-0.004, 0.0, 0.0045):
        ph = 2 * np.pi * f * (1 + d) * t + rng.uniform(0, 6.28)
        w = w + sum(np.sin(k * ph) / k for k in range(1, 9) if k * f < 6000)
    e = np.where(t < dur, np.clip(t / 0.35, 0, 1), np.exp(-(t - dur) / 0.25))
    return w / 3 * e * fade(n, int(0.01 * RATE), int(0.1 * RATE)) * vel

def accordion(f, dur, vel, rng):
    """Accordion: two reeds a hair apart, so the tone gently beats."""
    n = int((dur + 0.12) * RATE); t = np.arange(n) / RATE
    w = 0
    for d in (-0.0025, 0.0025):
        ph = 2 * np.pi * f * (1 + d) * t
        w = w + sum(np.sin(k * ph) * (1 / k if k % 2 else 0.6 / k) for k in range(1, 10) if k * f < 6000)
    e = np.where(t < dur, np.clip(t / 0.02, 0, 1), np.exp(-(t - dur) / 0.04))
    return w / 2 * e * fade(n, int(0.008 * RATE), int(0.03 * RATE)) * vel

INSTR = {'ep': epiano, 'box': musicbox, 'pulse': pulse_lead, 'soft': soft_lead, 'bass': bass, 'ocarina': ocarina,
         'flute': flute, 'marimba': marimba, 'harp': harp, 'clarinet': clarinet, 'strings': strings, 'accordion': accordion}

# ---------------------------------------------------------------- scores

# Chord symbols as note lists (voiced around middle C). A score is a list of bars, each bar a list of
# (beat, length, chord) for the piano; melodies are lists of (beat, length, note) with beats counted from the start.

def chord(root, kind, octave=3):
    shapes = {
        'maj7': [0, 4, 7, 11], 'maj9': [0, 4, 7, 11, 14], 'm7': [0, 3, 7, 10], 'm9': [0, 3, 7, 10, 14],
        '7': [0, 4, 7, 10], '9': [0, 4, 10, 14], '13': [0, 4, 10, 14, 21], '7sus': [0, 5, 7, 10], '6': [0, 4, 7, 9],
        'add9': [0, 4, 7, 14], '': [0, 4, 7], 'm': [0, 3, 7], 'm11': [0, 3, 10, 14, 17], '9sus': [0, 5, 10, 14], '7b9': [0, 4, 10, 13],
    }
    r = midi(root + str(octave))
    notes = [r + s for s in shapes[kind]]
    # keep the voicing between G3 and E5, dropping the root an octave for the bass to take it
    out = []
    for m in notes[1:] if len(notes) > 3 else notes:
        while m < 55: m += 12
        while m > 76: m -= 12
        out.append(m)
    return sorted(set(out)), r - 12

TRACKS = {}

# Melodies follow a few simple rules so they sing like a hometown theme: only notes of the key, a chord note on
# every strong beat (beats 1 and 3 of a bar), mostly small steps, few short notes, and a short idea that comes back.

def bars(*bs, beats=4):
    """Melody written bar by bar: each bar a list of (length in beats, note or None for a rest)."""
    out, t = [], 0.0
    for bar in bs:
        b0 = t
        for ln, nt in bar:
            if nt: out.append((t, ln, nt))
            t += ln
        assert abs(t - b0 - beats) < 1e-6, bar
    return out

# Day: "Porch Light" in D major, 78 bpm.
DAY_PROG = [('D', 'maj7'), ('B', 'm7'), ('G', 'maj7'), ('A', '7sus'),
            ('D', 'maj7'), ('B', 'm7'), ('G', 'maj7'), ('A', '7'),
            ('G', 'maj7'), ('A', '7'), ('F#', 'm7'), ('B', 'm7'),
            ('G', 'maj7'), ('A', '7'), ('D', 'maj7'), ('A', '7sus')]
DAY_MEL = bars(
    [(1, 'F#4'), (1, 'A4'), (1.5, 'D5'), (.5, 'C#5')],      # the little idea: up the chord, a step back
    [(2, 'B4'), (1, 'A4'), (1, 'F#4')],
    [(1, 'G4'), (1, 'B4'), (1, 'D5'), (1, 'B4')],
    [(3, 'A4'), (1, None)],
    [(1, 'F#4'), (1, 'A4'), (1.5, 'D5'), (.5, 'C#5')],      # the idea again
    [(1.5, 'B4'), (.5, 'C#5'), (1, 'D5'), (1, 'B4')],
    [(1, 'B4'), (1, 'A4'), (1, 'G4'), (1, 'F#4')],
    [(1, 'E4'), (1, 'F#4'), (2, 'E4')],
    [(1.5, 'D5'), (.5, 'B4'), (1, 'D5'), (1, 'E5')],        # the middle lifts a little higher
    [(2, 'C#5'), (1, 'A4'), (1, 'B4')],
    [(1.5, 'A4'), (.5, 'F#4'), (1, 'A4'), (1, 'C#5')],
    [(3, 'B4'), (1, None)],
    [(1, 'G4'), (1, 'B4'), (1, 'D5'), (1, 'B4')],           # and comes home
    [(1.5, 'C#5'), (.5, 'B4'), (2, 'A4')],
    [(3, 'D5'), (1, None)],
    [(2, 'E4'), (2, None)],
)
TRACKS['day'] = dict(
    bpm=78, swing=0.58, prog=DAY_PROG, lead='pulse', lead_vol=0.13, lead_oct=0,
    melody=DAY_MEL, intro_bars=4, comp='lazy', drums='day', box_arp=True,
    bass_line='walk', wobble=0.0016, cutoff=5200, crackle=0.010, room=0.20, seed=3,
)

# Night: "Streetlamps" in F major, 70 bpm, music box and a soft wave-table voice, brushes.
NIGHT_PROG = [('F', 'maj7'), ('D', 'm7'), ('Bb', 'maj7'), ('C', '7sus'),
              ('F', 'maj7'), ('A', 'm7'), ('Bb', 'maj7'), ('C', '7'),
              ('Bb', 'maj7'), ('C', '7'), ('A', 'm7'), ('D', 'm7'),
              ('Bb', 'maj7'), ('C', '7'), ('F', 'maj7'), ('C', '7sus')]
NIGHT_MEL = bars(
    [(2, 'C5'), (1, 'A4'), (1, 'F4')],
    [(3, 'A4'), (1, 'G4')],
    [(1, 'F4'), (1, 'G4'), (2, 'Bb4')],
    [(3, 'G4'), (1, None)],
    [(2, 'C5'), (1, 'A4'), (1, 'C5')],
    [(3, 'E5'), (1, 'D5')],
    [(1.5, 'D5'), (.5, 'C5'), (2, 'Bb4')],
    [(2, 'G4'), (2, 'C5')],
    [(2, 'D5'), (2, 'F5')],
    [(3, 'E5'), (1, 'C5')],
    [(2, 'C5'), (1, 'A4'), (1, 'C5')],
    [(3, 'D5'), (1, None)],
    [(1, 'Bb4'), (1, 'D5'), (1.5, 'F5'), (.5, 'D5')],
    [(2, 'E5'), (2, 'C5')],
    [(3, 'A4'), (1, None)],
    [(2, 'G4'), (2, None)],
)
TRACKS['night'] = dict(
    bpm=70, swing=0.6, prog=NIGHT_PROG, lead='box', lead_vol=0.22, lead_oct=0,
    melody=NIGHT_MEL, double='soft', double_vol=0.05, intro_bars=4, comp='pads', drums='night', box_arp=False,
    bass_line='roots', wobble=0.0022, cutoff=4200, crackle=0.014, room=0.32, seed=7, crickets=True,
)

# Night, two ways: the bell alone, or the soft wave voice alone (no doubling).
TRACKS['night_bell'] = dict(TRACKS['night'], double=None, lead_vol=0.24)
TRACKS['night_wave'] = dict(TRACKS['night'], lead='soft', lead_vol=0.12, double=None)

# Morning: "Seedling Lane" in G major, 84 bpm. Flowing broken chords under a gentle lead, bright and open.
MORN_PROG = [('G', 'add9'), ('D', '6'), ('E', 'm7'), ('C', 'maj7'),
             ('G', 'add9'), ('E', 'm7'), ('A', 'm7'), ('D', '6'),
             ('C', 'maj7'), ('D', '6'), ('B', 'm7'), ('E', 'm7'),
             ('C', 'maj7'), ('D', '6'), ('G', 'add9'), ('D', '7sus')]
MORN_MEL = bars(
    [(1.5, 'B4'), (.5, 'C5'), (2, 'D5')],
    [(1, 'A4'), (1, 'B4'), (1, 'A4'), (1, 'F#4')],
    [(1.5, 'G4'), (.5, 'A4'), (2, 'B4')],
    [(3, 'G4'), (1, None)],
    [(1.5, 'B4'), (.5, 'C5'), (1, 'D5'), (1, 'G5')],
    [(2, 'E5'), (1, 'D5'), (1, 'B4')],
    [(1.5, 'C5'), (.5, 'B4'), (1, 'A4'), (1, 'C5')],
    [(2, 'D5'), (2, 'A4')],
    [(1, 'E5'), (1, 'G5'), (1, 'E5'), (1, 'D5')],
    [(1.5, 'F#5'), (.5, 'E5'), (2, 'D5')],
    [(1.5, 'D5'), (.5, 'B4'), (1, 'D5'), (1, 'F#5')],
    [(3, 'E5'), (1, None)],
    [(1, 'C5'), (1, 'E5'), (1, 'G5'), (1, 'E5')],
    [(1.5, 'F#5'), (.5, 'E5'), (1, 'D5'), (1, 'A4')],
    [(2, 'B4'), (2, 'G4')],
    [(2, 'A4'), (2, None)],
)
TRACKS['morning'] = dict(
    bpm=84, swing=0.55, prog=MORN_PROG, lead='pulse', lead_vol=0.17, lead_oct=0, key='G',
    melody=MORN_MEL, intro_bars=4, comp='flow', drums='day', box_arp=False,
    bass_line='roots', wobble=0.0014, cutoff=5600, crackle=0.008, room=0.24, seed=11,
)

# Kite Hill: A major, 80 bpm. An ocarina over a harp rolling through each chord; it starts high and steps down.
KITE_PROG = [('A', 'add9'), ('E', '6'), ('F#', 'm7'), ('D', 'maj7'),
             ('A', 'add9'), ('C#', 'm7'), ('D', 'maj7'), ('E', '7'),
             ('D', 'maj7'), ('E', '6'), ('C#', 'm7'), ('F#', 'm7'),
             ('B', 'm7'), ('E', '7'), ('A', 'add9'), ('E', '7sus')]
KITE_MEL = bars(
    [(2, 'E5'), (1, 'C#5'), (1, 'B4')],
    [(1.5, 'B4'), (.5, 'C#5'), (1, 'B4'), (1, 'G#4')],
    [(2, 'A4'), (1, 'C#5'), (1, 'E5')],
    [(3, 'F#5'), (1, None)],
    [(2, 'E5'), (1, 'C#5'), (1, 'B4')],
    [(1.5, 'C#5'), (.5, 'B4'), (1, 'G#4'), (1, 'E4')],
    [(1, 'F#4'), (1, 'A4'), (1, 'D5'), (1, 'C#5')],
    [(3, 'B4'), (1, None)],
    [(1, 'A4'), (1, 'D5'), (1.5, 'F#5'), (.5, 'E5')],
    [(2, 'E5'), (1, 'C#5'), (1, 'B4')],
    [(1.5, 'G#4'), (.5, 'B4'), (1, 'C#5'), (1, 'E5')],
    [(2, 'C#5'), (1, 'A4'), (1, 'C#5')],
    [(1.5, 'D5'), (.5, 'C#5'), (1, 'B4'), (1, 'A4')],
    [(1, 'G#4'), (1, 'B4'), (1, 'D5'), (1, 'B4')],
    [(3, 'A4'), (1, None)],
    [(2, 'E4'), (2, None)],
)
TRACKS['kite'] = dict(
    bpm=80, swing=0.56, prog=KITE_PROG, lead='ocarina', lead_vol=0.15, lead_oct=0, key='A',
    melody=KITE_MEL, intro_bars=4, comp='flow', comp_inst='harp', pad=True, drums='day', box_arp=False,
    bass_line='roots', wobble=0.0014, cutoff=5600, crackle=0.008, room=0.26, seed=13,
)

# Market Morning: C major, 92 bpm. A marimba tune, accordion chords on the off-beats, a bouncing bass.
MARKET_PROG = [('C', '6'), ('F', 'maj7'), ('G', '7'), ('C', '6'),
               ('A', 'm7'), ('D', 'm7'), ('G', '7'), ('C', '6'),
               ('F', '6'), ('G', '7'), ('E', 'm7'), ('A', 'm7'),
               ('F', 'maj7'), ('G', '7'), ('C', '6'), ('G', '7sus')]
MARKET_MEL = bars(
    [(1, 'E5'), (.5, 'D5'), (.5, 'E5'), (1, 'G5'), (1, 'E5')],
    [(1, 'F5'), (.5, 'E5'), (.5, 'D5'), (2, 'C5')],
    [(1, 'D5'), (.5, 'C5'), (.5, 'B4'), (1, 'G4'), (1, 'B4')],
    [(3, 'C5'), (1, None)],
    [(1, 'C5'), (.5, 'B4'), (.5, 'C5'), (1, 'E5'), (1, 'C5')],
    [(1, 'D5'), (.5, 'E5'), (.5, 'F5'), (2, 'A5')],
    [(1, 'G5'), (.5, 'F5'), (.5, 'E5'), (1, 'D5'), (1, 'B4')],
    [(2, 'C5'), (2, None)],
    [(1, 'A4'), (.5, 'C5'), (.5, 'D5'), (1, 'F5'), (1, 'D5')],
    [(1, 'B4'), (.5, 'D5'), (.5, 'E5'), (2, 'G5')],
    [(1, 'E5'), (.5, 'D5'), (.5, 'B4'), (1, 'G4'), (1, 'B4')],
    [(3, 'A4'), (1, None)],
    [(1, 'F4'), (.5, 'A4'), (.5, 'C5'), (1, 'F5'), (1, 'E5')],
    [(1, 'D5'), (.5, 'C5'), (.5, 'B4'), (1, 'D5'), (1, 'G4')],
    [(1, 'C5'), (1, 'E5'), (2, 'C5')],
    [(2, 'D5'), (2, None)],
)
TRACKS['market'] = dict(
    bpm=92, swing=0.6, prog=MARKET_PROG, lead='marimba', lead_vol=0.26, lead_oct=0, key='C',
    melody=MARKET_MEL, intro_bars=4, comp='bounce', comp_inst='accordion', comp_gain=1.2, drums='day', box_arp=False,
    bass_line='bounce', wobble=0.0012, cutoff=6000, crackle=0.008, room=0.18, seed=17,
)

# Rainy Window: Bb major, 66 bpm. A clarinet over soft strings, brushes and rain on the glass.
RAIN_PROG = [('Bb', 'maj7'), ('G', 'm7'), ('Eb', 'maj7'), ('F', '7sus'),
             ('Bb', 'maj7'), ('D', 'm7'), ('Eb', 'maj7'), ('F', '7'),
             ('Eb', 'maj7'), ('F', '6'), ('D', 'm7'), ('G', 'm7'),
             ('Eb', 'maj7'), ('F', '7'), ('Bb', 'maj7'), ('F', '7sus')]
RAIN_MEL = bars(
    [(2, 'F5'), (1, 'D5'), (1, 'C5')],
    [(3, 'D5'), (1, 'Bb4')],
    [(1, 'G4'), (1, 'Bb4'), (2, 'Eb5')],
    [(3, 'C5'), (1, None)],
    [(2, 'F5'), (1, 'D5'), (1, 'C5')],
    [(2, 'A4'), (1, 'C5'), (1, 'D5')],
    [(1.5, 'Eb5'), (.5, 'D5'), (2, 'Bb4')],
    [(4, 'A4')],
    [(2, 'G5'), (1, 'D5'), (1, 'Eb5')],
    [(3, 'F5'), (1, 'D5')],
    [(2, 'C5'), (1, 'A4'), (1, 'C5')],
    [(3, 'Bb4'), (1, None)],
    [(1, 'Bb4'), (1, 'Eb5'), (2, 'G5')],
    [(2, 'F5'), (1, 'Eb5'), (1, 'C5')],
    [(4, 'D5')],
    [(2, 'C5'), (2, None)],
)
TRACKS['rain'] = dict(
    bpm=66, swing=0.58, prog=RAIN_PROG, lead='clarinet', lead_vol=0.10, lead_oct=0, key='Bb',
    melody=RAIN_MEL, intro_bars=4, comp='pads', comp_inst='strings', comp_gain=0.8, drums='night', box_arp=False,
    bass_line='roots', wobble=0.002, cutoff=4400, crackle=0.010, room=0.34, seed=19, rain=True,
)

# Lantern Walk: E major, 76 bpm. A flute with a skip in its step, piano, and a celesta twinkling between phrases.
LANTERN_PROG = [('E', 'maj7'), ('C#', 'm7'), ('A', 'maj7'), ('B', '7sus'),
                ('E', 'maj7'), ('G#', 'm7'), ('A', 'maj7'), ('B', '7'),
                ('A', 'maj7'), ('B', '6'), ('G#', 'm7'), ('C#', 'm7'),
                ('A', 'maj7'), ('B', '7'), ('E', 'maj7'), ('B', '7sus')]
LANTERN_MEL = bars(
    [(.5, 'B4'), (.5, 'C#5'), (1, 'E5'), (1, 'G#5'), (1, 'E5')],
    [(1.5, 'E5'), (.5, 'C#5'), (2, 'B4')],
    [(.5, 'A4'), (.5, 'B4'), (1, 'C#5'), (1, 'E5'), (1, 'C#5')],
    [(3, 'B4'), (1, None)],
    [(.5, 'B4'), (.5, 'C#5'), (1, 'E5'), (1, 'G#5'), (1, 'E5')],
    [(1.5, 'D#5'), (.5, 'F#5'), (2, 'G#5')],
    [(1, 'E5'), (1, 'C#5'), (1, 'A4'), (1, 'C#5')],
    [(2, 'B4'), (1, 'A4'), (1, 'F#4')],
    [(1, 'C#5'), (1, 'E5'), (1.5, 'A5'), (.5, 'G#5')],
    [(2, 'F#5'), (1, 'D#5'), (1, 'B4')],
    [(1, 'G#4'), (1, 'B4'), (1, 'D#5'), (1, 'B4')],
    [(3, 'C#5'), (1, None)],
    [(1, 'A4'), (.5, 'B4'), (.5, 'C#5'), (1, 'E5'), (1, 'C#5')],
    [(1.5, 'D#5'), (.5, 'C#5'), (1, 'B4'), (1, 'A4')],
    [(3, 'E5'), (1, None)],
    [(2, 'F#4'), (2, None)],
)
TRACKS['lantern'] = dict(
    bpm=76, swing=0.58, prog=LANTERN_PROG, lead='flute', lead_vol=0.14, lead_oct=0, key='E',
    melody=LANTERN_MEL, intro_bars=4, comp='lazy', drums='day', box_arp=True, box_vol=0.045,
    bass_line='walk', wobble=0.0016, cutoff=5200, crackle=0.010, room=0.24, seed=23,
)

# ---- No-beat tracks: clean, with no drums, like a classic town theme. A second voice joins in thirds below the tune.

# Windmill Path: F major, 86 bpm. Flute tune, harp rolling through the chords, a clarinet singing a third below.
WIND_PROG = [('F', 'add9'), ('C', '6'), ('D', 'm7'), ('Bb', 'maj7'),
             ('F', 'add9'), ('A', 'm7'), ('Bb', 'maj7'), ('C', '7'),
             ('Bb', 'maj7'), ('C', '6'), ('A', 'm7'), ('D', 'm7'),
             ('G', 'm7'), ('C', '7'), ('F', 'add9'), ('C', '7sus')]
WIND_MEL = bars(
    [(1, 'A4'), (1, 'A4'), (1, 'C5'), (1, 'F5')],
    [(2, 'E5'), (1, 'C5'), (1, 'D5')],
    [(1.5, 'D5'), (.5, 'C5'), (1, 'A4'), (1, 'F4')],
    [(3, 'F4'), (1, None)],
    [(1, 'A4'), (1, 'A4'), (1, 'C5'), (1, 'F5')],
    [(2, 'G5'), (1, 'E5'), (1, 'C5')],
    [(1.5, 'D5'), (.5, 'F5'), (1, 'D5'), (1, 'Bb4')],
    [(3, 'C5'), (1, None)],
    [(1, 'Bb4'), (1, 'D5'), (1, 'F5'), (1, 'D5')],
    [(2, 'E5'), (1, 'G5'), (1, 'E5')],
    [(1.5, 'C5'), (.5, 'E5'), (1, 'A5'), (1, 'G5')],
    [(3, 'F5'), (1, None)],
    [(1, 'D5'), (1, 'Bb4'), (1, 'G4'), (1, 'Bb4')],
    [(1.5, 'C5'), (.5, 'Bb4'), (1, 'G4'), (1, 'E4')],
    [(3, 'F4'), (1, None)],
    [(2, 'G4'), (2, None)],
)
TRACKS['windmill'] = dict(
    bpm=86, swing=0.55, prog=WIND_PROG, lead='flute', lead_vol=0.15, lead_oct=0, key='F', clean=True,
    melody=WIND_MEL, intro_bars=4, comp='flow', comp_inst='harp', pad=True, drums='none', box_arp=False,
    harm='clarinet', harm_vol=0.05, harm_from=1, repeat=2,
    bass_line='roots', wobble=0.0, cutoff=9000, crackle=0.0, room=0.26, seed=29,
)

# Old Oak Square: D major waltz, 3 beats to the bar, 116 bpm. A music box over strings, piano on beats two and three.
OAK_PROG = [('D', ''), ('D', ''), ('G', ''), ('A', ''),
            ('D', ''), ('B', 'm'), ('E', 'm'), ('A', ''),
            ('G', ''), ('A', ''), ('F#', 'm'), ('B', 'm'),
            ('E', 'm'), ('A', ''), ('D', ''), ('A', '7')]
OAK_MEL = bars(
    [(2, 'F#5'), (1, 'E5')],
    [(1, 'D5'), (1, 'E5'), (1, 'F#5')],
    [(2, 'G5'), (1, 'B4')],
    [(2, 'C#5'), (1, 'E5')],
    [(2, 'F#5'), (1, 'E5')],
    [(1, 'D5'), (1, 'C#5'), (1, 'B4')],
    [(2, 'B4'), (1, 'G4')],
    [(3, 'A4')],
    [(1, 'B4'), (1, 'D5'), (1, 'G5')],
    [(2, 'E5'), (1, 'C#5')],
    [(1, 'A4'), (1, 'C#5'), (1, 'F#5')],
    [(3, 'D5')],
    [(2, 'E5'), (1, 'G5')],
    [(1, 'E5'), (1, 'C#5'), (1, 'A4')],
    [(3, 'D5')],
    [(2, 'C#5'), (1, None)],
    beats=3,
)
TRACKS['oak'] = dict(
    bpm=116, beats=3, swing=0.5, prog=OAK_PROG, lead='box', lead_vol=0.2, lead_oct=0, key='D', clean=True,
    melody=OAK_MEL, intro_bars=4, comp='waltz', comp_inst='ep', pad=True, drums='none', box_arp=False,
    harm='flute', harm_vol=0.05, harm_from=1, repeat=2,
    bass_line='waltz', wobble=0.0, cutoff=9000, crackle=0.0, room=0.3, seed=31,
)

# Paper Boats: A major, 96 bpm. All handheld voices: the square-wave lead, a wave-table harmony and arpeggios.
BOAT_PROG = [('A', ''), ('E', ''), ('F#', 'm'), ('D', ''),
             ('A', ''), ('E', ''), ('D', ''), ('E', ''),
             ('D', ''), ('E', ''), ('C#', 'm'), ('F#', 'm'),
             ('B', 'm'), ('E', ''), ('A', ''), ('E', '')]
BOAT_MEL = bars(
    [(.5, 'E5'), (.5, 'E5'), (.5, 'C#5'), (.5, 'E5'), (1, 'A5'), (1, 'E5')],
    [(1, 'G#5'), (.5, 'F#5'), (.5, 'E5'), (2, 'B4')],
    [(.5, 'C#5'), (.5, 'C#5'), (.5, 'A4'), (.5, 'C#5'), (1, 'F#5'), (1, 'C#5')],
    [(3, 'D5'), (1, None)],
    [(.5, 'E5'), (.5, 'E5'), (.5, 'C#5'), (.5, 'E5'), (1, 'A5'), (1, 'E5')],
    [(1, 'G#5'), (.5, 'B5'), (.5, 'G#5'), (2, 'E5')],
    [(1, 'F#5'), (.5, 'E5'), (.5, 'D5'), (1, 'A4'), (1, 'D5')],
    [(3, 'E5'), (1, None)],
    [(1, 'A4'), (1, 'D5'), (1, 'F#5'), (1, 'D5')],
    [(1, 'B4'), (1, 'E5'), (1, 'G#5'), (1, 'E5')],
    [(1.5, 'C#5'), (.5, 'E5'), (1, 'G#5'), (1, 'E5')],
    [(3, 'F#5'), (1, None)],
    [(1, 'D5'), (.5, 'C#5'), (.5, 'B4'), (1, 'F#5'), (1, 'D5')],
    [(1, 'E5'), (.5, 'D5'), (.5, 'C#5'), (1, 'B4'), (1, 'G#4')],
    [(3, 'A4'), (1, None)],
    [(2, 'B4'), (2, None)],
)
TRACKS['boats'] = dict(
    bpm=96, swing=0.5, prog=BOAT_PROG, lead='pulse', lead_vol=0.14, lead_oct=0, key='A', clean=True,
    melody=BOAT_MEL, intro_bars=4, comp='flow', comp_inst='soft', comp_gain=0.7, drums='none', box_arp=False,
    harm='soft', harm_vol=0.06, harm_from=1, repeat=2,
    bass_line='walk', wobble=0.0, cutoff=9000, crackle=0.0, room=0.18, seed=37,
)

# Tidepool Lane: C major, 72 bpm. A slow ocarina over a marimba rolling through each chord and soft strings.
TIDE_PROG = [('C', 'maj7'), ('A', 'm7'), ('F', 'maj7'), ('G', '7sus'),
             ('C', 'maj7'), ('E', 'm7'), ('F', 'maj7'), ('G', '7'),
             ('F', 'maj7'), ('G', '6'), ('E', 'm7'), ('A', 'm7'),
             ('D', 'm7'), ('G', '7'), ('C', 'maj7'), ('G', '7sus')]
TIDE_MEL = bars(
    [(3, 'G5'), (1, 'E5')],
    [(2, 'E5'), (1, 'C5'), (1, 'D5')],
    [(2, 'C5'), (1, 'A4'), (1, 'C5')],
    [(3, 'D5'), (1, None)],
    [(3, 'G5'), (1, 'E5')],
    [(2, 'B4'), (1, 'D5'), (1, 'E5')],
    [(1.5, 'F5'), (.5, 'E5'), (2, 'C5')],
    [(4, 'B4')],
    [(2, 'A4'), (1, 'C5'), (1, 'F5')],
    [(2, 'E5'), (1, 'D5'), (1, 'B4')],
    [(1.5, 'G4'), (.5, 'B4'), (2, 'E5')],
    [(3, 'C5'), (1, None)],
    [(2, 'F5'), (1, 'D5'), (1, 'A4')],
    [(2, 'B4'), (1, 'D5'), (1, 'F5')],
    [(3, 'E5'), (1, None)],
    [(2, 'D5'), (2, None)],
)
TRACKS['tidepool'] = dict(
    bpm=72, swing=0.55, prog=TIDE_PROG, lead='ocarina', lead_vol=0.16, lead_oct=0, key='C', clean=True,
    melody=TIDE_MEL, intro_bars=4, comp='flow', comp_inst='marimba', pad=True, drums='none', box_arp=False,
    harm='strings', harm_vol=0.035, harm_from=1, repeat=2,
    bass_line='roots', wobble=0.0, cutoff=9000, crackle=0.0, room=0.32, seed=41,
)

def check_melody(name):
    """The rules above, checked: in key, and a chord note on beats 1 and 3."""
    T = TRACKS[name]; key = T.get('key') or {'day': 'D'}.get(name, 'F')
    scale = {(midi(key + '4') + s) % 12 for s in (0, 2, 4, 5, 7, 9, 11)}
    bad = []
    for beat, ln, nt in T['melody']:
        m = midi(nt) % 12
        if m not in scale: bad.append(f'{nt} at {beat} is out of key')
        bt = T.get('beats', 4)
        if (beat % bt) in ((0, 2) if bt == 4 else (0,)):
            root, kind = T['prog'][int(beat // bt) % len(T['prog'])]
            notes, broot = chord(root, kind)
            if m not in {x % 12 for x in notes} | {broot % 12}: bad.append(f'{nt} at {beat} is not in {root}{kind}')
    return bad

# ---------------------------------------------------------------- render

def render(name, clean=False):
    """clean=True leaves out the lofi finish (warble, dark low-pass, hiss, crackle) and lifts the treble back."""
    T = TRACKS[name]
    clean = clean or T.get('clean', False)
    rng = np.random.default_rng(T['seed'])
    beats = T.get('beats', 4); rep_n = T.get('repeat', 1)
    spb = 60.0 / T['bpm']; bar = beats * spb
    prog = T['prog'] * rep_n; intro = T['intro_bars']
    plen = len(T['prog']) * beats
    melody = [(b0 + k * plen, ln, nt, k) for k in range(rep_n) for b0, ln, nt in T['melody']]
    nbars = intro + len(prog)
    total = nbars * bar
    n = int(total * RATE) + RATE * 3
    L = {k: np.zeros(n) for k in ('keys', 'lead', 'bass', 'drums', 'box', 'fx')}

    def add(track, at, w, pan=0.0):
        i = int(at * RATE)
        if i >= n: return
        e = min(n, i + len(w)); L[track][i:e] += w[:e - i]

    def swing(beat):
        """Push the off-beat eighths late, so the groove sways."""
        whole = np.floor(beat); frac = beat - whole
        if abs(frac - 0.5) < 1e-6: frac = T['swing']
        elif abs(frac - 0.25) < 1e-6: frac = T['swing'] / 2
        elif abs(frac - 0.75) < 1e-6: frac = 0.5 + T['swing'] / 2
        return (whole + frac) * spb

    def chords_at(b):
        return prog[(b - intro) % len(prog)] if b >= intro else prog[(len(prog) - intro + b) % len(prog)]

    comp = INSTR[T.get('comp_inst', 'ep')]
    # --- keys: a lazy, slightly rolled comping pattern (day) or long soft pads (night)
    for b in range(nbars):
        root, kind = chords_at(b)
        notes, broot = chord(root, kind)
        t0 = b * bar
        if T['comp'] == 'flow':                                      # flowing broken chords: low, up, and back, in eighths
            r = broot + 12
            while r > 55: r -= 12
            up = [n_ for n_ in notes if n_ > r + 7][:3] or notes[:3]
            seq = [r, r + 7] + up + up[-2::-1] + [r + 7]
            seq = (seq + [r + 7] * 8)[:8]
            for k, m in enumerate(seq):
                add('keys', t0 + swing(k * 0.5), comp(mhz(m), 0.9 * spb, (0.13 if k % 2 == 0 else 0.09) * T.get('comp_gain', 1.0) * rng.uniform(0.85, 1.0), rng))
            for m in notes:                                          # and a quiet held chord under them
                add('keys', t0 + 0.01, (strings if T.get('pad') else epiano)(mhz(m), 3.8 * spb, 0.035 * (0.7 if T.get('pad') else 1), rng))
            hits = []
        else:
          hits = {'lazy': [(0, 1.6, 0.9), (1.5 + 0.08, 0.9, 0.55), (2.5, 1.2, 0.7), (3.5, 0.5, 0.45)],
                  'bounce': [(1, 0.45, 0.8), (3, 0.45, 0.7), (3.5, 0.4, 0.4)],          # off-beat chord stabs over the oom-pah bass
                  'pads': [(0, 3.8, 0.75), (2.5, 1.4, 0.35)],
                  'waltz': [(1, 0.85, 0.75), (2, 0.85, 0.6)]}[T['comp']]
        for beat, ln, v in hits:
            for k, m in enumerate(notes):
                roll = k * {'lazy': 0.018, 'bounce': 0.004}.get(T['comp'], 0.03) + rng.uniform(0, 0.008)
                add('keys', t0 + swing(beat) + roll, comp(mhz(m), ln * spb, v * 0.11 * T.get('comp_gain', 1.0) * rng.uniform(0.85, 1.0), rng))
        # --- bass
        if b >= 1:
            if T['bass_line'] == 'walk':
                pat = [(0, 1.4, 0), (1.5, .5, 7), (2.5, 1.0, 0 if b % 2 else 12), (3.5, .5, 10 if 'm' in kind or kind in ('7', '13', '9', '7sus') else 11)]
            elif T['bass_line'] == 'waltz':
                pat = [(0, 0.95, 0 if b % 2 == 0 else 7)]
            elif T['bass_line'] == 'bounce':
                pat = [(0, .8, 0), (2, .8, 7)]
            else:
                pat = [(0, 2.6, 0), (2.5, 1.4, 7)]
            for beat, ln, iv in pat:
                m = broot + iv
                while m > 50: m -= 12
                while m < 36: m += 12
                add('bass', t0 + swing(beat), bass(mhz(m), ln * spb, 0.24 * (0.75 if T['drums'] == 'none' else 1.0), rng))
        # --- music box arpeggio sparkles (day), up and back down the chord, every other bar
        if T['box_arp'] and b >= intro and b % 2 == 1:
            arp = [m + 12 for m in notes][:4]
            for k, m in enumerate(arp + arp[-2:0:-1]):
                add('box', t0 + swing(2 + k * 0.25), musicbox(mhz(m), 0.2, T.get('box_vol', 0.05), rng))
        # --- drums from bar 2 on (the intro is keys and crackle)
        if b >= 2 and T['drums'] != 'none':
            for beat in range(4):
                if T['drums'] == 'day':
                    if beat in (0,) or (beat == 2 and b % 2 == 0): add('drums', t0 + beat * spb, kick(0.45, rng))
                    if beat == 2 and b % 2 == 1: add('drums', t0 + swing(2.5), kick(0.32, rng))
                    if beat in (1, 3): add('drums', t0 + beat * spb + 0.012, snare(0.18, rng))
                    for h in (0, 0.5):
                        add('drums', t0 + swing(beat + h), hat((0.06 if h == 0 else 0.04) * rng.uniform(0.7, 1.1), rng))
                else:
                    if beat == 0 or (beat == 2 and b % 4 == 3): add('drums', t0 + beat * spb, kick(0.42, rng))
                    if beat in (1, 3): add('drums', t0 + beat * spb + 0.02, snare(0.16, rng, brush=True))
                    add('drums', t0 + swing(beat + 0.5), shaker(0.035 * rng.uniform(0.7, 1.1), rng))

    # --- lead melody, after the intro
    lead = INSTR[T['lead']]
    key_pcs = sorted({(midi(T.get('key', 'C') + '4') + s_) % 12 for s_ in (0, 2, 4, 5, 7, 9, 11)})
    def third_below(m):
        # two steps down the key's scale: a sweet harmony that stays in key
        for _ in range(2):
            m -= 1
            while m % 12 not in key_pcs: m -= 1
        return m
    for beat, ln, nt, k in melody:
        if T.get('harm') and k >= T.get('harm_from', 0):
            at = intro * bar + swing(beat) + 0.012
            add('lead', at, INSTR[T['harm']](mhz(third_below(midi(nt))), ln * spb * 0.95, T['harm_vol'], rng))
        at = intro * bar + swing(beat) + rng.uniform(-0.006, 0.01)
        f = hz(nt) * 2 ** T['lead_oct']
        add('lead', at, lead(f, ln * spb * 0.95, T['lead_vol'] * rng.uniform(0.9, 1.0), rng))
        if T.get('double'):
            add('lead', at + 0.01, INSTR[T['double']](f / 2, ln * spb, T['double_vol'], rng))

    # --- rain on the window: soft filtered noise that swells slowly, and the odd drop
    if T.get('rain'):
        tt0 = np.arange(n) / RATE
        r = lowpass(highpass(np.random.default_rng(21).standard_normal(n), 400), 3500) * (0.012 + 0.005 * np.sin(2 * np.pi * tt0 / total))
        L['fx'] += r
        for k in range(int(total * 3)):
            at = rng.uniform(0, total); f = rng.uniform(1800, 3200); m = int(0.04 * RATE); t = np.arange(m) / RATE
            add('fx', at, np.sin(2 * np.pi * f * (1 + 2 * t) * t) * np.exp(-t * 90) * rng.uniform(0.004, 0.012))

    # --- night air: faint crickets
    if T.get('crickets'):
        for k in range(int(total * 1.3)):
            at = rng.uniform(0, total); f = rng.uniform(4300, 4900); m = int(0.18 * RATE); t = np.arange(m) / RATE
            chirp = np.sin(2 * np.pi * f * t) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 28 * t))) * np.sin(np.pi * t / 0.18) ** 2
            add('fx', at, chirp * 0.006)

    # --- mix, with the keys and bass ducking softly under the kick
    duck = np.ones(n)
    for b in (range(2, nbars) if T['drums'] != 'none' else []):
        for beat in (0, 2):
            i = int((b * bar + beat * spb) * RATE); m = int(0.35 * RATE)
            seg = 1 - 0.28 * np.exp(-np.arange(m) / (0.09 * RATE))
            e = min(n, i + m); duck[i:e] = np.minimum(duck[i:e], seg[:e - i])
    keys = lowpass(L['keys'], 7000 if clean else 3800) * duck
    lead_bus = lowpass(L['lead'], (4500 if clean else 2600) if T['lead'] == 'pulse' else (9000 if clean else 6000))
    bass_bus = lowpass(L['bass'], 900) * (0.6 + 0.4 * duck)
    drums = lowpass(L['drums'], 7000) * (0.7 if clean else 1.0)

    # stereo: keys a touch left and right by delaying one side, lead centre, box right, hats spread
    def st(x, pan=0.0, delay=0.0):
        d = int(delay * RATE)
        l = x * np.sqrt(0.5 * (1 - pan)); r = x * np.sqrt(0.5 * (1 + pan))
        if d: r = np.concatenate([np.zeros(d), r[:-d]])
        return np.stack([l, r])

    mix = st(keys, -0.05, 0.011) + st(lead_bus, 0.0) + st(bass_bus, 0.0) + st(drums, 0.0) + st(L['box'], 0.35, 0.006) + st(L['fx'], 0.0, 0.017)

    # a small room: decaying noise, a bit darker each way
    ir_n = int(1.8 * RATE); ti = np.arange(ir_n) / RATE
    room = []
    for s in (11, 12):
        ir = np.random.default_rng(s).standard_normal(ir_n) * np.exp(-ti / 0.45)
        ir = lowpass(ir, 3000); ir[:int(0.012 * RATE)] = 0; ir /= np.sqrt(np.sum(ir ** 2))
        room.append(ir)
    send = st(keys * 0.8 + lead_bus * 1.0, 0) + st(L['box'] * 1.2, 0.3)
    wet = np.stack([convolve(send[0], room[0]), convolve(send[1], room[1])]) * T['room']
    mix = mix + wet

    # lofi finish: tape wobble (slow pitch drift), warm low-pass, gentle saturation, vinyl hiss and crackle
    tt = np.arange(n) / RATE
    drift = (0.0 if clean else T['wobble']) * (np.sin(2 * np.pi * 0.31 * tt) + 0.5 * np.sin(2 * np.pi * 0.73 * tt + 1.3))
    pos = np.arange(n) - drift * RATE * 2.0                          # a few ms of drifting delay: about a tenth of a semitone of warble
    pos = np.clip(pos, 0, n - 1)
    mix = np.stack([np.interp(pos, np.arange(n), ch) for ch in mix])
    mix = np.stack([lowpass(ch, 14000 if clean else T['cutoff'], 1) for ch in mix])
    mix = np.stack([highpass(ch, 35, 1) for ch in mix])
    # trim to the loop and fold the tail back into the start so it loops without a gap
    ln = int(total * RATE)
    tail = mix[:, ln:]
    mix = mix[:, :ln].copy()
    mix[:, :tail.shape[1]] += tail
    # vinyl hiss and crackle, made for exactly one loop (circular filtering, so the seam is clean too)
    hiss = lowpass(np.random.default_rng(5).standard_normal(ln), 5000) * 0.0025
    crack = np.zeros(ln)
    prng = np.random.default_rng(6)
    for p in prng.integers(0, ln - 60, int(total * 9)):
        crack[p:p + 40] += prng.standard_normal(40) * np.exp(-np.arange(40) / 6) * prng.uniform(0.2, 1)
    crack = bandpass(crack, 800, 6000) * T['crackle']
    if not clean: mix = mix + hiss + crack
    peak = np.max(np.abs(mix))
    mix = np.tanh(mix / peak * 1.15) / np.tanh(1.15) * 0.82
    return mix

def write(path, mix):
    pcm = (np.clip(mix.T, -1, 1) * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(pcm.tobytes())

if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'music')
    clean = '--clean' in sys.argv
    names = [a for a in sys.argv[2:] if a != '--clean'] or list(TRACKS)
    os.makedirs(out, exist_ok=True)
    for nm in names:
        assert not check_melody(nm), check_melody(nm)
        m = render(nm, clean)
        write(os.path.join(out, nm + ('_clean' if clean else '') + '.wav'), m)
        print(nm, f'{m.shape[1] / RATE:.1f} s')
