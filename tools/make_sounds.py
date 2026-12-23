"""Synthesises the FLINT Studio jingles (pure Python, no dependencies). Run: python tools/make_sounds.py"""
import array, math, os, random, wave

SR = 44100
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "flint", "assets")
C5, E5, G5, C6, E6, G6 = 523.25, 659.25, 783.99, 1046.5, 1318.5, 1567.98
C4, G4, C3 = 261.63, 392.0, 130.81


def bell(freq, dur, amp=1.0, decay=3.2):
    out = []
    for i in range(int(dur * SR)):
        t = i / SR
        env = min(1.0, t / 0.004) * math.exp(-decay * t)
        v = (math.sin(2 * math.pi * freq * t) + 0.45 * math.sin(2 * math.pi * 2 * freq * t) * math.exp(-2 * t)
             + 0.2 * math.sin(2 * math.pi * 3.01 * freq * t) * math.exp(-4 * t))
        out.append(amp * env * v)
    return out


def pad(freq, dur, amp, attack=0.25):
    out = []
    for i in range(int(dur * SR)):
        t = i / SR
        env = min(1.0, t / attack) * math.exp(-1.7 * t) if t < dur - 0.2 else 0
        out.append(amp * env * (math.sin(2 * math.pi * freq * t) + 0.3 * math.sin(2 * math.pi * 2 * freq * t)))
    return out


def spark(amp=0.7):
    rnd, out, prev = random.Random(7), [], 0.0
    for i in range(int(0.09 * SR)):
        t = i / SR
        n = rnd.uniform(-1, 1)
        hp, prev = n - prev, n                                   # crude high-pass: bright crackle
        out.append(amp * (0.55 * hp * math.exp(-t * 70) + 0.5 * math.sin(2 * math.pi * 3136 * t) * math.exp(-t * 45)))
    return out


def add(buf, samples, start):
    s = int(start * SR)
    for i, v in enumerate(samples):
        if s + i < len(buf): buf[s + i] += v


def finish(dry, name, tail=0.0):
    wet = list(dry)
    for d, g in ((0.037, 0.34), (0.053, 0.27), (0.071, 0.2), (0.097, 0.15), (0.131, 0.1)):
        k = int(d * SR)
        for i in range(k, len(dry)): wet[i] += g * dry[i - k]
    right = [0.0] * int(0.013 * SR) + [0.92 * v for v in wet]          # Haas delay for stereo width
    right = right[:len(wet)]
    peak = max(max(abs(v) for v in wet), max(abs(v) for v in right))
    scale = 0.88 / peak
    fade = int(0.12 * SR)
    frames = array.array("h")
    for i in range(len(wet)):
        f = min(1.0, (len(wet) - i) / fade)
        frames.append(int(max(-1, min(1, wet[i] * scale * f)) * 32767))
        frames.append(int(max(-1, min(1, right[i] * scale * f)) * 32767))
    with wave.open(os.path.join(OUT, name), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(frames.tobytes())
    return len(wet) / SR


def intro():
    buf = [0.0] * int(2.6 * SR)
    add(buf, spark(), 0.10)                                             # the flint strike
    add(buf, pad(C3, 2.2, 0.30, 0.9), 0.1)                              # warm swell underneath
    for i, (f, a) in enumerate(((C5, .55), (E5, .5), (G5, .5), (C6, .55))):
        add(buf, bell(f, 1.4, a), 0.28 + i * 0.12)                      # rising arpeggio as the F builds
    for f, a in ((C5, .4), (G5, .35), (E6, .42), (G6, .2)):
        add(buf, bell(f, 1.9, a, 2.2), 0.95)                            # the chord as the wordmark lands
    add(buf, spark(0.35), 1.55)                                         # a last glint on the tagline
    add(buf, bell(C6 * 2, 0.9, 0.18, 4.5), 1.6)
    return finish(buf, "intro.wav")


def outro():
    buf = [0.0] * int(2.0 * SR)
    for i, (f, a) in enumerate(((G5, .5), (E5, .5), (C5, .55))):
        add(buf, bell(f, 1.3, a, 3.4), 0.05 + i * 0.16)                 # gentle descent
    for f, a in ((C4, .45), (G4, .3), (C5, .3), (E5, .22)):
        add(buf, bell(f, 1.6, a, 2.0), 0.55)                            # resolving chord
    add(buf, pad(C3, 1.7, 0.28, 0.4), 0.45)
    for k, t0 in enumerate((0.9, 1.15, 1.35)):
        add(buf, bell(C6 * (1 + k * 0.25), 0.5, 0.12, 6), t0)           # embers fading
    return finish(buf, "outro.wav")


if __name__ == "__main__":
    print("intro.wav %.2fs, outro.wav %.2fs" % (intro(), outro()))
