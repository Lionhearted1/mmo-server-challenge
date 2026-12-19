#!/usr/bin/env python3
"""Builds the vehicle engine loops for the city: one short seamless loop per kind of engine.

Everything is synthesized from numbers (no samples). Each loop is exactly LOOP seconds long and every part of it is
periodic over that length (pulse trains, filtered noise, tones), and all filtering is circular, so the end runs
straight back into the start with no click. render/cityaudio.js plays them under the music, louder as a vehicle
passes the camera. Output is the same on every run.

    cd assets/tools && python3 build_vehicle_sfx.py ../sfx/vehicles    # writes <sound>.wav for every sound below

To change one sound, edit its function here (or drop in any mono .wav loop with the same name) and rebuild.
Which vehicle uses which sound, how loud and how far it carries is in assets/sfx/vehicles/vehicles.json.
"""
import os, sys, wave
import numpy as np

RATE = 22050
LOOP = 2.0
N = int(RATE * LOOP)
t = np.arange(N) / RATE


def fr(f):            # snap a frequency to the loop's grid so it repeats exactly
    return round(f * LOOP) / LOOP


def spectral(x, resp):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / RATE)
    return np.fft.irfft(X * resp(f), len(x))


def lowpass(x, fc, order=2):
    return spectral(x, lambda f: 1 / np.sqrt(1 + (f / fc) ** (2 * order)))


def highpass(x, fc, order=2):
    return spectral(x, lambda f: 1 / np.sqrt(1 + (fc / np.maximum(f, 1e-3)) ** (2 * order)))


def bandpass(x, lo, hi, order=2):
    return highpass(lowpass(x, hi, order), lo, order)


def cconv(x, k):      # circular convolution (keeps the loop seamless)
    kk = np.zeros(N); kk[:len(k)] = k[:N]
    return np.fft.irfft(np.fft.rfft(x) * np.fft.rfft(kk), N)


def noise(rng):
    return rng.standard_normal(N)


def ring(freqs, decay, amps=None):
    """A short exhaust 'pop': decaying resonances."""
    n = int(RATE * decay * 6); tt = np.arange(n) / RATE
    amps = amps or [1.0] * len(freqs)
    return sum(a * np.sin(2 * np.pi * f * tt) for f, a in zip(freqs, amps)) * np.exp(-tt / decay)


def pulses(rate, rng, jitter=0.12, pattern=None, swing=0.0):
    """One impulse per engine firing; small random level changes make it sound alive."""
    cycles = int(round(rate * LOOP)); x = np.zeros(N)
    for i in range(cycles):
        pos = int(round(i * N / cycles + swing * (i % 2) * N / cycles)) % N
        a = 1.0 - jitter * rng.random()
        if pattern: a *= pattern[i % len(pattern)]
        x[pos] += a
    return x


def tone(f, a=1.0, ph=0.0):
    return a * np.sin(2 * np.pi * fr(f) * t + ph)


def am(rate, depth):
    return 1 - depth * 0.5 * (1 - np.cos(2 * np.pi * fr(rate) * t))


def norm(x, peak=0.7):
    x = x - x.mean()
    return x / (np.abs(x).max() + 1e-9) * peak


# ---------------------------------------------------------------- the sounds

def scooter(rng):            # small two-stroke: a quick, buzzy putter
    x = cconv(pulses(52, rng, 0.25), ring([420, 950, 1900], 0.006, [1, 0.6, 0.25]))
    x = bandpass(x, 140, 3200) * am(3.5, 0.25)
    x += 0.10 * lowpass(noise(rng), 600)
    return norm(lowpass(x, 2600))


def car(rng):                # a calm petrol hum with a little road noise
    x = cconv(pulses(38, rng, 0.1), ring([110, 260, 520], 0.016, [1, 0.45, 0.15]))
    x = lowpass(x, 700)
    x += 0.22 * bandpass(noise(rng), 120, 520) * am(1.5, 0.3)
    return norm(x)


def truck(rng):              # buses, vans and food trucks: slow diesel with a soft clatter
    p = pulses(26, rng, 0.15)
    x = cconv(p, ring([78, 180, 360], 0.024, [1, 0.6, 0.25]))
    clat = cconv(p, ring([1700, 2600], 0.003)) * 0.25
    x = lowpass(x + clat, 1100)
    x += 0.2 * bandpass(noise(rng), 90, 420)
    return norm(x)


def sports(rng):             # a throaty, uneven burble
    x = cconv(pulses(62, rng, 0.1, pattern=[1, 0.62, 0.9, 0.55]), ring([150, 380, 760], 0.012, [1, 0.55, 0.2]))
    x = lowpass(x, 1400)
    x += 0.12 * bandpass(noise(rng), 150, 700)
    return norm(x)


def limo(rng):               # big, smooth and very quiet
    x = cconv(pulses(33, rng, 0.03), ring([88, 176], 0.03, [1, 0.3]))
    x = lowpass(x, 420)
    x += 0.12 * bandpass(noise(rng), 80, 300)
    return norm(x)


def electric(rng):           # robotaxi: a soft motor whine over tyre noise
    x = tone(410, 0.5) + tone(820, 0.12) + tone(1230, 0.05)
    x *= am(0.5, 0.15)
    x += 0.9 * bandpass(noise(rng), 120, 600)
    return norm(lowpass(x, 1500))


def heli(rng):               # rotor chop with a faint turbine
    chop = cconv(pulses(6, rng, 0.08), np.exp(-np.arange(int(RATE * 0.2)) / (RATE * 0.035)))
    x = bandpass(noise(rng), 180, 1400) * (0.15 + chop)
    x += 0.8 * cconv(pulses(6, rng, 0.05), ring([48, 96], 0.04, [1, 0.4]))
    x += tone(2100, 0.02)
    return norm(lowpass(x, 2400))


def drone(rng):              # four small rotors, slightly out of tune with each other
    x = sum(tone(f, 1, i) + tone(2 * f, 0.4, i) + tone(3 * f, 0.15, i) for i, f in enumerate([196, 201, 205.5, 210]))
    x = x * am(4, 0.2) + 0.25 * bandpass(noise(rng), 300, 2500)
    return norm(bandpass(x, 150, 3000))


def prop(rng):               # small propeller plane (and the blimp, quieter)
    x = cconv(pulses(85, rng, 0.08), ring([300, 640], 0.004, [1, 0.4]))
    x += 0.6 * cconv(pulses(28, rng, 0.1), ring([84, 168], 0.02, [1, 0.3]))
    x += 0.15 * bandpass(noise(rng), 200, 1200)
    return norm(lowpass(x, 1800))


def jet(rng):                # a high, distant roar
    w = noise(rng)
    x = lowpass(w, 1100) + 0.8 * lowpass(noise(rng), 220) + 0.15 * bandpass(noise(rng), 2500, 4000)
    x += tone(3200, 0.01)
    return norm(x * am(0.5, 0.1))


SOUNDS = dict(scooter=scooter, car=car, truck=truck, sports=sports, limo=limo, electric=electric,
              heli=heli, drone=drone, prop=prop, jet=jet)


def write(path, x):
    s = np.clip(x * 32767, -32768, 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE); w.writeframes(s.tobytes())


if __name__ == '__main__':
    out = sys.argv[1] if len(sys.argv) > 1 else '../sfx/vehicles'
    os.makedirs(out, exist_ok=True)
    for i, (name, fn) in enumerate(SOUNDS.items()):
        x = fn(np.random.default_rng(1000 + i))
        write(os.path.join(out, name + '.wav'), x)
        print(name, f'{LOOP:.1f} s')
