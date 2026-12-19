#!/usr/bin/env python3
"""Builds the UI sound effects: one file per sound in assets/sfx/ui/, plus assets/sfx/ui/sounds.json, the list the game
reads (each sound's file, where it plays and how long it is).

Everything is synthesized here, nothing is sampled, so the output is the same on every run. The style is an
8-bit handheld: two pulse channels (12.5/25/50% duty), a 4-bit stepped wave channel and a noise channel, with
volume envelopes that move in 1/64 s steps the way old sound chips did. The tunes are our own.

    cd assets/tools && python3 build_sfx.py            # writes ../sfx/ui/<sound>.wav and ../sfx/ui/sounds.json

To change one sound, edit its function here and rebuild, or drop any short .wav into assets/sfx/ui/ with the same
name (the list only needs editing for a new name or a different file).
"""
import json, os, sys, wave
import numpy as np

RATE = 22050
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, '..', 'sfx', 'ui')

def hz(note):
    """'C5', 'F#6', 'Bb4' -> frequency."""
    names = {'C': 0, 'D': 2, 'E': 4, 'F': 5, 'G': 7, 'A': 9, 'B': 11}
    n = names[note[0]]; i = 1
    while note[i] in '#b': n += 1 if note[i] == '#' else -1; i += 1
    return 440.0 * 2 ** ((n + 12 * (int(note[i:]) + 1) - 69) / 12)

def env_steps(n, vol, decay, attack=0.0):
    """Volume envelope quantized to 16 levels and 1/64 s steps. decay = seconds from full to silent (0 = hold)."""
    t = np.arange(n) / RATE
    t = np.floor(t * 64) / 64
    a = np.ones(n) if attack <= 0 else np.clip(t / attack, 0, 1)
    d = np.ones(n) if decay <= 0 else np.clip(1 - (t - attack) / decay, 0, 1)
    return np.round(a * d * 15) / 15 * vol

def osc(kind, f0, n, duty=0.5, sweep=0.0, vib=0.0, seed=1):
    """One channel's raw wave. sweep = octaves per second (pitch slide), vib = vibrato depth in semitones."""
    t = np.arange(n) / RATE
    f = f0 * 2 ** (sweep * t)
    if vib: f = f * 2 ** (vib / 12 * np.sin(2 * np.pi * 7 * t))
    ph = np.cumsum(f) / RATE
    if kind == 'pulse':
        return np.where((ph % 1) < duty, 1.0, -1.0) - (2 * duty - 1)   # AC-coupled like the real output stage, so thin pulses don't sit off-centre
    if kind == 'wave':                                   # 4-bit stepped triangle, like a wave-table channel
        tri = 1 - 4 * np.abs((ph % 1) - 0.5)
        return np.round(tri * 7.5) / 7.5
    if kind == 'noise':                                  # 15-bit LFSR clocked at f, short mode for a metallic hiss
        rng = np.random.default_rng(seed)
        steps = np.floor(ph * 8).astype(int)
        table = np.where(rng.random(steps.max() + 2) < 0.5, 1.0, -1.0)
        return table[steps]
    raise ValueError(kind)

def smooth(x, sec):
    """One-pole smoothing with a time constant of sec (used on envelopes, not on the wave)."""
    a = np.exp(-1 / (sec * RATE)); y = np.empty_like(x); v = 0.0
    for i, u in enumerate(x): v = a * v + (1 - a) * u; y[i] = v
    return y

STRETCH = 1.5     # every sound plays 1.5x longer than its score says (same pitch), so taps feel relaxed, not rushed
RING = 0.07       # each note rings out for up to 70 ms after it ends instead of stopping

def note(buf, at, dur, kind, f, vol=0.5, decay=None, duty=0.5, sweep=0.0, vib=0.0, attack=0.0, seed=1):
    at, dur, attack = at * STRETCH, dur * STRETCH, attack * STRETCH
    decay = dur if decay is None else decay * STRETCH
    sweep = sweep / STRETCH                              # the same pitch slide, spread over the longer note
    i0, n, nr = int(at * RATE), int(dur * RATE), int(RING * RATE)
    if isinstance(f, str): f = hz(f)
    e = env_steps(n, vol, decay, attack)
    e = np.concatenate([e, e[-1] * np.exp(-np.arange(nr) / (0.022 * RATE))])   # ring out from wherever the note stopped
    e = smooth(e, 0.004)                                 # round off the 1/64 s steps so each one doesn't click
    k1 = min(len(e), int(0.006 * RATE)); e[:k1] *= np.linspace(0, 1, k1) ** 2   # every note eases in, never starts dead
    k2 = min(len(e), int(0.012 * RATE)); e[-k2:] *= np.linspace(1, 0, k2) ** 2
    w = osc(kind, f, n + nr, duty, sweep, vib, seed) * e
    end = min(len(buf), i0 + n + nr); buf[i0:end] += w[:end - i0]

GAIN = {'lose': .8, 'cursor': .6, 'tab': .75, 'poke': .7, 'toggle_on': .85, 'toggle_off': .85, 'pickup': .85, 'send': .85}   # small taps sit a little under the big moments

def finish(buf, gain=1.0):
    # two gentle 1-pole low-passes (~4.5 kHz) so the square edges stay bright but never sharp on phone speakers
    for _ in range(2):
        a = np.exp(-2 * np.pi * 4500 / RATE); y = np.empty_like(buf); s = 0.0
        for i, x in enumerate(buf): s = a * s + (1 - a) * x; y[i] = s
        buf = y
    # trim silence, then a 5 ms fade in and a 40 ms fade out so nothing clicks or cuts off
    nz = np.nonzero(np.abs(y) > 1e-3)[0]; y = y[:nz[-1] + 1] if len(nz) else y[:1]
    y = np.concatenate([y, np.zeros(int(0.02 * RATE))])
    k = min(len(y), int(0.005 * RATE)); y[:k] *= np.linspace(0, 1, k)
    k = min(len(y), int(0.04 * RATE)); y[-k:] *= np.linspace(1, 0, k) ** 2
    peak = np.max(np.abs(y)) or 1; y = y / peak * 0.5 * gain
    return np.round(y * 2047) / 2047                     # a light level crush keeps a little handheld grit without buzzy tails

def new(sec): return np.zeros(int((sec * STRETCH + RING + 0.05) * RATE))

# ---------------------------------------------------------------- the sounds
S = {}
def sound(fn): S[fn.__name__] = fn; return fn

@sound
def cursor():                     # moving the selection: one short tick
    b = new(.06); note(b, 0, .035, 'pulse', 'A6', .45, duty=.125); return b
@sound
def select():                     # confirm / OK: quick up-step
    b = new(.12); note(b, 0, .04, 'pulse', 'E6', .5, duty=.25); note(b, .04, .07, 'pulse', 'B6', .5, duty=.25, decay=.07); return b
@sound
def back():                       # close / cancel: down-step, softer
    b = new(.12); note(b, 0, .04, 'pulse', 'G5', .45, duty=.25); note(b, .04, .07, 'pulse', 'D5', .42, duty=.25, decay=.07); return b
@sound
def tab():                        # switching tabs: crisp double click
    b = new(.07); note(b, 0, .02, 'pulse', 'D7', .4, duty=.125); note(b, .025, .03, 'pulse', 'A6', .35, duty=.125); return b
@sound
def pad_open():                   # HypePad slides up: rising arpeggio over a little whoosh
    b = new(.3)
    for i, n in enumerate(['C5', 'G5', 'C6', 'E6']): note(b, i * .035, .09, 'pulse', n, .38, duty=.25, decay=.09)
    note(b, 0, .18, 'noise', 900, .12, sweep=2.5, decay=.18)
    note(b, .14, .14, 'wave', 'C4', .4, decay=.14); return b
@sound
def pad_close():                  # HypePad slides down
    b = new(.26)
    for i, n in enumerate(['E6', 'C6', 'G5']): note(b, i * .035, .08, 'pulse', n, .34, duty=.25, decay=.08)
    note(b, 0, .16, 'noise', 1800, .1, sweep=-3, decay=.16); return b
@sound
def menu():                       # a window opens (settings, menu, profile)
    b = new(.22); note(b, 0, .2, 'pulse', 'G5', .3, duty=.5, attack=.02, decay=.2, vib=.15)
    note(b, 0, .2, 'pulse', 'D6', .25, duty=.25, attack=.02, decay=.2); note(b, 0, .2, 'wave', 'G4', .4, decay=.2); return b
@sound
def toggle_on():
    b = new(.08); note(b, 0, .03, 'pulse', 'C6', .45, duty=.125); note(b, .03, .045, 'pulse', 'G6', .45, duty=.125); return b
@sound
def toggle_off():
    b = new(.08); note(b, 0, .03, 'pulse', 'G6', .4, duty=.125); note(b, .03, .045, 'pulse', 'C6', .38, duty=.125); return b
@sound
def buy():                        # paying: register clunk then a bright two-tone ring
    b = new(.36); note(b, 0, .03, 'noise', 3000, .3, decay=.03, seed=4)
    note(b, .03, .06, 'pulse', 'D6', .45, duty=.5); note(b, .07, .28, 'pulse', 'A6', .45, duty=.5, decay=.28)
    note(b, .07, .28, 'pulse', 'D7', .18, duty=.125, decay=.2, vib=.1); return b
@sound
def sell():                       # selling: the ring the other way round
    b = new(.3); note(b, 0, .06, 'pulse', 'A6', .42, duty=.5); note(b, .05, .22, 'pulse', 'E6', .42, duty=.5, decay=.22)
    note(b, 0, .03, 'noise', 3000, .25, decay=.03, seed=4); return b
@sound
def collect():                    # collecting earnings: a little cascade of coins
    b = new(.5)
    for i, n in enumerate(['C7', 'E7', 'G6', 'C7', 'E7', 'G7']): note(b, i * .045, .12, 'pulse', n, .32, duty=.125 if i % 2 else .25, decay=.12)
    note(b, .27, .22, 'wave', 'C5', .45, decay=.22); return b
@sound
def error():                      # can't do that: low buzz
    b = new(.2); note(b, 0, .08, 'pulse', 'C#4', .45, duty=.5); note(b, .09, .1, 'pulse', 'C4', .45, duty=.5, decay=.1); return b
@sound
def equip():                      # arm a consumable / show a decoration: a quick shing
    b = new(.26); note(b, 0, .2, 'pulse', 'E6', .35, duty=.125, sweep=1.2, decay=.2)
    note(b, .03, .2, 'pulse', 'B6', .25, duty=.25, sweep=1.2, decay=.2); note(b, 0, .05, 'noise', 6000, .15, decay=.05); return b
@sound
def pickup():                     # HQ: lift a piece of furniture
    b = new(.12); note(b, 0, .1, 'pulse', 'G5', .45, duty=.25, sweep=3.2, decay=.1); return b
@sound
def place():                      # HQ: set it down
    b = new(.16); note(b, 0, .05, 'noise', 500, .5, decay=.05, seed=7); note(b, 0, .08, 'wave', 'A3', .55, sweep=-1.5, decay=.08)
    note(b, .05, .06, 'pulse', 'E6', .3, duty=.125); return b
@sound
def store():                      # HQ: put it back in storage
    b = new(.18); note(b, 0, .16, 'pulse', 'C6', .4, duty=.25, sweep=-3.5, decay=.16); note(b, 0, .12, 'noise', 2000, .12, sweep=-2, decay=.12); return b
@sound
def bump():                       # HQ: it doesn't fit there
    b = new(.1); note(b, 0, .08, 'wave', 'E3', .6, decay=.08); note(b, 0, .04, 'noise', 400, .3, decay=.04, seed=9); return b
@sound
def poke():                       # tapping an item to see what it is
    b = new(.07); note(b, 0, .05, 'wave', 'C6', .5, decay=.05); note(b, .015, .04, 'pulse', 'G6', .2, duty=.125); return b
@sound
def send():                       # chat message sent: bwip
    b = new(.12); note(b, 0, .1, 'pulse', 'A5', .4, duty=.25, sweep=4, decay=.1); return b
@sound
def map_open():                   # big map unfolds: paper rustle plus a blip
    b = new(.24); note(b, 0, .16, 'noise', 2500, .25, attack=.03, decay=.16, seed=3); note(b, .1, .1, 'pulse', 'F6', .3, duty=.25, decay=.1); return b
@sound
def map_close():
    b = new(.18); note(b, 0, .12, 'noise', 2000, .22, decay=.12, seed=5); note(b, .04, .08, 'pulse', 'C6', .25, duty=.25, decay=.08); return b
@sound
def pin():                        # drop a pin on a map
    b = new(.2); note(b, 0, .07, 'pulse', 'C7', .35, duty=.125, sweep=-6, decay=.07); note(b, .07, .1, 'wave', 'G5', .5, decay=.1)
    note(b, .07, .03, 'noise', 800, .2, decay=.03); return b
@sound
def book():                       # ride booked: happy little three-note sting
    b = new(.46)
    for i, (n, d) in enumerate([('G5', .07), ('B5', .07), ('D6', .26)]): note(b, i * .075, d, 'pulse', n, .42, duty=.5, decay=d)
    note(b, .15, .26, 'pulse', 'G6', .18, duty=.125, decay=.26, vib=.2); note(b, 0, .4, 'wave', 'G3', .45, decay=.4); return b
@sound
def emote():                      # emote sent: bubble pop
    b = new(.1); note(b, 0, .08, 'pulse', 'C6', .4, duty=.5, sweep=5, decay=.08); note(b, .02, .03, 'noise', 5000, .15); return b
@sound
def page():                       # tutorial / pager next page: flick
    b = new(.1); note(b, 0, .06, 'noise', 4000, .3, sweep=-2, decay=.06, seed=2); note(b, .03, .05, 'pulse', 'D6', .25, duty=.125); return b
@sound
def interact():                   # walking up and pressing E / tapping the prompt
    b = new(.14); note(b, 0, .05, 'pulse', 'B5', .45, duty=.5); note(b, .05, .08, 'pulse', 'E6', .45, duty=.5, decay=.08); return b
@sound
def notify():                     # a good toast that arrived by itself
    b = new(.24); note(b, 0, .06, 'pulse', 'A5', .3, duty=.25); note(b, .06, .16, 'pulse', 'E6', .3, duty=.25, decay=.16, vib=.15); return b
@sound
def fanfare():                    # gold toast: promotion, big moments outside the minigames
    b = new(.8)
    seq = [('C6', .07), ('E6', .07), ('G6', .1), ('C7', .46)]
    t = 0
    for n, d in seq: note(b, t, d - .01, 'pulse', n, .4, duty=.5, decay=d); note(b, t, d - .01, 'pulse', hz(n) / 2 * 1.5, .22, duty=.25, decay=d); t += d
    note(b, .24, .44, 'wave', 'C4', .5, decay=.44); note(b, .24, .44, 'pulse', 'E6', .2, duty=.125, decay=.44, vib=.2); return b
@sound
def start():                      # PLAY on the title screen
    b = new(.5)
    for i, n in enumerate(['C5', 'E5', 'G5', 'C6', 'E6', 'G6']): note(b, i * .04, .1, 'pulse', n, .35, duty=.25, decay=.1)
    note(b, .24, .26, 'pulse', 'C7', .3, duty=.5, decay=.26, vib=.15); note(b, 0, .5, 'wave', 'C3', .45, decay=.5); return b

# ---- minigame results: one for a win, one for a loss, shared by pitch, poach and duel
@sound
def win():                        # a bright run up into a held major chord, with a little sparkle on top
    b = new(1.25)
    seq = [('G5', 'E5', .08), ('C6', 'G5', .08), ('E6', 'C6', .08), ('D6', 'B5', .06), ('E6', 'C6', .06), ('G6', 'E6', .55)]
    t = 0
    for n, h, d in seq:
        last = d > .3
        note(b, t, d - .01, 'pulse', n, .38, duty=.25, decay=d, vib=.18 if last else 0)
        note(b, t, d - .01, 'pulse', h, .2, duty=.125, decay=d); t += d
    note(b, 0, .22, 'wave', 'C4', .45, decay=.22); note(b, .24, .12, 'wave', 'G3', .45, decay=.12); note(b, .36, .55, 'wave', 'C4', .5, decay=.55)
    for i, n in enumerate(['E7', 'G7', 'C8']): note(b, .5 + i * .07, .05, 'pulse', n, .12, duty=.125, decay=.05)
    note(b, .36, .4, 'noise', 7000, .05, attack=.1, decay=.3, seed=9); return b
@sound
def lose():                       # a gentle step down into a soft minor chord that sags a little: no buzz, no harsh hit
    b = new(1.15)
    seq = [('G5', .13), ('Eb5', .13), ('C5', .15), ('D5', .6)]
    t = 0
    for n, d in seq:
        last = d > .3
        note(b, t, d - .01, 'pulse', n, .32, duty=.5, decay=d, sweep=-.12 if last else 0, vib=.22 if last else 0); t += d
    note(b, .41, .6, 'pulse', 'Bb4', .16, duty=.125, decay=.6, sweep=-.12)
    note(b, 0, .4, 'wave', 'C4', .4, decay=.4); note(b, .41, .6, 'wave', 'G3', .45, decay=.6, sweep=-.12); return b

# ---- minigame transitions: one sting per minigame, played with the wipe from the city (render/transition.js).
# Each lands its big hit at 0.41 s of score time (0.62 s played), the moment the wipe closes and the scene cuts in.
@sound
def trans_pitch():                # into the pitch: a drum roll that swells into a bright stage chord
    b = new(.9)
    note(b, 0, .41, 'noise', 2600, .16, attack=.36, decay=0, seed=5)
    for i, n in enumerate(['C5', 'E5', 'G5', 'C6', 'E6', 'G6', 'C7']): note(b, .03 + .05 * i, .045, 'pulse', n, .26, duty=.25)
    for n, d, v in [('C6', .25, .32), ('E6', .5, .26), ('G6', .125, .24)]: note(b, .41, .44, 'pulse', n, v, duty=d, decay=.44, vib=.12)
    note(b, .41, .46, 'wave', 'C4', .55, decay=.46); note(b, .41, .06, 'noise', 5000, .25, decay=.06, seed=3)
    return b
@sound
def trans_poach():                # into the raid: a sneaky walking bass, a whoosh, then a sly minor stab
    b = new(.9)
    for i, n in enumerate(['E4', 'D#4', 'D4', 'C#4']): note(b, .075 * i, .06, 'wave', n, .55, decay=.07)
    note(b, .26, .15, 'noise', 500, .28, sweep=5, attack=.13, decay=0, seed=4)
    for i, n in enumerate(['E5', 'G5', 'B5', 'D6']): note(b, .27 + .035 * i, .03, 'pulse', n, .24, duty=.125)
    note(b, .41, .4, 'pulse', 'E6', .3, duty=.25, decay=.4); note(b, .41, .4, 'pulse', 'B5', .22, duty=.5, decay=.4, vib=.2)
    note(b, .41, .42, 'wave', 'E3', .55, decay=.42); note(b, .41, .07, 'noise', 900, .35, decay=.07, seed=8)
    return b
@sound
def trans_duel():                 # into the duel: a tremolo climb, a heavy slam as the halves meet, thunder over the
    b = new(1.36)                    # face-off, a stamp when VS lands, and a rush as the halves split again
    for i in range(12): note(b, .034 * i, .034, 'pulse', ('A5', 'E5')[i % 2], .2 + .012 * i, duty=.25, sweep=.25 * (i // 4))
    note(b, 0, .41, 'wave', 'A2', .4, sweep=2.2, decay=0)
    note(b, .41, .14, 'noise', 260, .6, decay=.14, seed=9); note(b, .41, .48, 'wave', 'A2', .62, sweep=-1.2, decay=.48)
    note(b, .43, .3, 'pulse', 'A5', .2, duty=.5, decay=.3, vib=.3); note(b, .43, .3, 'pulse', 'E6', .14, duty=.25, decay=.3)
    for at, v in ((.44, .5), (.6, .42), (.8, .46)):          # thunder: a bright crack, then a low rumble under it
        note(b, at, .05, 'noise', 1800, v, decay=.05, seed=int(at * 100)); note(b, at + .01, .3, 'noise', 70, v * .7, decay=.3, seed=3)
    note(b, .53, .1, 'pulse', 'E5', .3, duty=.5, decay=.1); note(b, .53, .1, 'pulse', 'A5', .26, duty=.25, decay=.1)   # VS stamp
    note(b, .53, .16, 'wave', 'A3', .4, decay=.16)
    note(b, .63, .36, 'pulse', 'E4', .12, duty=.125, decay=0, vib=.6)                  # a low buzz while they stare down
    note(b, 1.06, .22, 'noise', 500, .3, sweep=1.5, attack=.12, decay=0, seed=5)       # the rush as the halves part
    note(b, 1.1, .18, 'pulse', 'A5', .2, duty=.25, decay=.18); note(b, 1.14, .2, 'pulse', 'E6', .16, duty=.25, decay=.2)
    return b

def write_wav(path, y):
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes((np.clip(y, -1, 1) * 32767).astype('<i2').tobytes())

# where each sound plays in the game (written into the list file)
WHERE = {
    'cursor': 'Pick in a list, +/-, volume sliders', 'select': 'OK, confirm, most buttons', 'back': 'Close, cancel, Esc',
    'tab': 'Switch tabs', 'pad_open': 'Open the HypePad', 'pad_close': 'Close the HypePad', 'menu': 'A window opens',
    'toggle_on': 'A setting turns on', 'toggle_off': 'A setting turns off', 'buy': 'Buy, buy shares, buy turf',
    'sell': 'Sell shares', 'collect': 'Collect earnings', 'error': 'Bad news toast, not now', 'equip': 'Arm or show an item',
    'pickup': 'HQ: pick up furniture', 'place': 'HQ: set it down', 'store': 'HQ: back to storage', 'bump': "HQ: doesn't fit there",
    'poke': 'HQ: tap a teammate', 'send': 'Send a chat message', 'map_open': 'The big map opens', 'map_close': 'The big map closes',
    'pin': 'Drop a pin on the map', 'book': 'Book a Surge ride', 'emote': 'Send an emote', 'page': 'Tutorial: next page',
    'interact': 'E at a prompt', 'notify': 'Good news toast', 'fanfare': 'Promoted (gold toast)', 'start': 'PLAY on the title screen',
    'win': 'You won a pitch, poach or duel', 'lose': 'You lost a pitch, poach or duel',
    'trans_pitch': 'Into a pitch (with its wipe)', 'trans_poach': 'Into a poach (with its wipe)', 'trans_duel': 'Into a duel (with its face-off)',
}

def main():
    os.makedirs(OUT, exist_ok=True)
    meta = {'about': 'UI sounds, one file per sound, built by assets/tools/build_sfx.py (synthesized, our own). '
                     'To swap a sound, replace its file (keep the name) or point "file" at a new one. '
                     'gain (0..1, optional) sets its loudness in the game.', 'sounds': {}}
    total = 0.0
    for name, fn in S.items():
        y = finish(fn(), GAIN.get(name, 1.0)); write_wav(os.path.join(OUT, name + '.wav'), y)
        meta['sounds'][name] = {'file': name + '.wav', 'plays': WHERE.get(name, ''), 'seconds': round(len(y) / RATE, 2)}
        total += len(y) / RATE
    with open(os.path.join(OUT, 'sounds.json'), 'w') as f: json.dump(meta, f, indent=1)
    kb = sum(os.path.getsize(os.path.join(OUT, n + '.wav')) for n in S) // 1024
    print(f"{len(S)} sounds, {total:.2f} s, {kb} KB in {os.path.normpath(OUT)}")

if __name__ == '__main__': main()
