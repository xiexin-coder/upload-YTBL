#!/usr/bin/env python3
"""60s tutorial soundtrack: original 80 BPM bed + UI foley + free edge-tts narration."""
import asyncio, json, math, os, random, struct, subprocess, wave

HERE = os.path.dirname(os.path.abspath(__file__))
SR = 44100
BEAT = 0.75
DUR = 60.0
N = int(round(DUR * SR))
OUT = os.path.join(HERE, 'audio')
os.makedirs(OUT, exist_ok=True)
os.makedirs(os.path.join(OUT, 'narration'), exist_ok=True)

L = [0.0] * N
R = [0.0] * N


def add(start, dur, fn, pan=0.0, gain=1.0):
    i0 = max(0, int(start * SR)); i1 = min(N, int((start + dur) * SR))
    if i1 <= i0: return
    gl = math.cos((pan + 1) * math.pi / 4) * gain
    gr = math.sin((pan + 1) * math.pi / 4) * gain
    for i in range(i0, i1):
        v = fn((i - i0) / SR)
        L[i] += v * gl; R[i] += v * gr


def env(t, dur, attack=.004, decay=.98):
    a = min(1.0, t / attack) if attack > 0 else 1.0
    return a * max(0.0, 1.0 - t / dur) ** decay


def pluck(freq, dur=.55):
    def f(t):
        return env(t, dur, .003, 2.4) * (math.sin(2 * math.pi * freq * t)
               + .36 * math.sin(4 * math.pi * freq * t) * math.exp(-t * 9)
               + .14 * math.sin(6 * math.pi * freq * t) * math.exp(-t * 14))
    return f


def bass(freq, dur=.68):
    def f(t):
        s = math.sin(2 * math.pi * freq * t) + .22 * math.sin(4 * math.pi * freq * t)
        return env(t, dur, .006, 1.6) * math.tanh(s * 1.4)
    return f


def kick(dur=.24):
    def f(t):
        return env(t, dur, .001, 1.4) * math.sin(2 * math.pi * (45 * t + 95 / 32 * (1 - math.exp(-t * 32))))
    return f


rng = random.Random(20261226)


def noise_hit(dur, decay, hp=False):
    buf = [rng.uniform(-1, 1) for _ in range(int(dur * SR) + 3)]
    if hp:
        buf = [buf[i] - .94 * buf[i - 1] for i in range(1, len(buf))] + [0.0]
    def f(t):
        i = int(t * SR)
        return (buf[i] if i < len(buf) else 0.0) * env(t, dur, .001, decay)
    return f


def sweep(f0, f1, dur, amp=1.0):
    def f(t):
        k = t / dur
        return amp * env(t, dur, .005, 1.2) * math.sin(2 * math.pi * (f0 + (f1 - f0) * k) * t)
    return f


CHORDS = [
    ([261.63, 329.63, 392.00], 130.81),
    ([246.94, 293.66, 392.00], 98.00),
    ([220.00, 261.63, 329.63], 110.00),
    ([261.63, 349.23, 440.00], 87.31),
]


def intensity(sec):
    if sec < 10: return .78
    if sec < 38: return .62
    if sec < 48: return .85
    if sec < 54.5: return .72
    return .9


for b in range(80):
    t = b * BEAT
    if t >= 59.0: break
    ci = (b // 4) % 4
    tones, root = CHORDS[ci]
    k = intensity(t)
    if b % 4 == 0:
        for j, fr in enumerate(tones):
            add(t, 3.0, lambda x, fr=fr: math.sin(2 * math.pi * fr * x) * .33, pan=(j - 1) * .35, gain=.055 * k)
    add(t, .7, bass(root, .68), pan=0, gain=.11 * k)
    if b % 2 == 0: add(t, .24, kick(), gain=.23 * k)
    if b % 4 == 2: add(t, .17, noise_hit(.17, 2.2), pan=.05, gain=.06 * k)
    add(t, .055, noise_hit(.055, 3.0, hp=True), pan=-.18, gain=.022 * k)
    add(t + BEAT / 2, .05, noise_hit(.05, 3.2, hp=True), pan=.18, gain=.016 * k)
    arp = [0, 1, 2, 1, 2, 0, 1, 2]
    f = tones[arp[b % 8]] * (2 if b % 8 >= 4 else 1)
    add(t + .02, .52, pluck(f, .52), pan=(-.25 if b % 2 else .25), gain=.066 * k)
    if 10 <= t < 54.5 and b % 2 == 1:
        add(t + BEAT / 2, .38, pluck(tones[(b + 1) % 3] * 2, .38), pan=.3, gain=.034 * k)


def pop(start, f0=520, f1=900, gain=.10):
    add(start, .14, sweep(f0, f1, .14), pan=.2, gain=gain)


def ding(start, freqs, gain=.07, dur=.7):
    for i, fr in enumerate(freqs):
        add(start + i * .085, dur, pluck(fr, dur), pan=(i - .5) * .3, gain=gain)


# scene transitions / UI foley
pop(0.25, 420, 760, .11)                       # opening
pop(0.95, 620, 980, .08)                       # browser window in
ding(5.55, [880, 1108, 1318], .055, .5)        # success toast stamp
for st in (10.0, 17.5, 25.0, 38.0, 48.0):
    add(st + .02, .22, sweep(300, 900, .22), pan=-.1, gain=.055)
    pop(st + .02, 520, 880, .075)
add(12.15, .08, noise_hit(.08, 3.0), gain=.07)  # enter key
add(27.35, .08, noise_hit(.08, 3.0), gain=.07)
ding(32.45, [523.25, 659.25, 783.99, 1046.5], .075, .9)   # deploy success
add(38.45, .35, sweep(150, 90, .35), gain=.16)            # warning thump
add(38.82, .30, sweep(140, 85, .30), gain=.15)
for i, tt in enumerate((49.1, 49.6, 50.1, 50.6)):
    pop(tt, 560 + i * 60, 980 + i * 60, .05)              # next-step cards
ding(54.7, [392, 523.25, 659.25, 783.99], .08, 1.4)       # end card
ding(57.9, [1046.5], .05, .9)

fade_in, fade_out = int(.4 * SR), int(2.2 * SR)
for i in range(N):
    g = 1.0
    if i < fade_in: g *= i / fade_in
    if i > N - fade_out: g *= max(0.0, (N - i) / fade_out)
    L[i] *= g; R[i] *= g

music_path = os.path.join(OUT, 'music.wav')
with wave.open(music_path, 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
    buf = bytearray()
    for a, b in zip(L, R):
        buf += struct.pack('<hh', int(max(-1, min(1, a)) * 32767), int(max(-1, min(1, b)) * 32767))
    w.writeframes(buf)
print('WROTE', music_path)

# ---------- narration ----------
SB = json.load(open(os.path.join(HERE, 'narration.json'), encoding='utf-8'))


def probe(path):
    o = subprocess.check_output(['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], text=True)
    return float(o.strip())


import edge_tts


async def synth_one(sem, lang, idx, item, voice):
    async with sem:
        path = os.path.join(OUT, 'narration', f'{lang}-{idx:02d}.mp3')
        last = 0.0
        for rate in ('+0%', '+8%', '+15%', '+22%', '+30%'):
            ok = False
            for attempt in range(4):
                try:
                    await asyncio.wait_for(
                        edge_tts.Communicate(item['text'], voice, rate=rate, receive_timeout=30).save(path),
                        timeout=60)
                    last = probe(path)
                    ok = True
                    break
                except Exception as e:
                    print('  retry', lang, idx, rate, attempt, type(e).__name__)
                    await asyncio.sleep(1.2 + attempt)
            if not ok:
                raise RuntimeError(f'edge-tts failed for {lang}-{idx:02d} at {rate}')
            if last <= item['max_dur']:
                return (lang, idx, last, rate, path)
        return (lang, idx, last, rate, path)


async def synth_all():
    sem = asyncio.Semaphore(2)
    jobs = [(lang, i, it) for lang in ('zh', 'en') for i, it in enumerate(SB[lang])]
    return await asyncio.gather(*[synth_one(sem, l, i, it, SB['voices'][l]) for l, i, it in jobs])


results = asyncio.run(synth_all())
by_key = {(l, i): (d, r, p) for l, i, d, r, p in results}
overflow = False
for lang in ('zh', 'en'):
    print('===', lang, '===')
    for i, item in enumerate(SB[lang]):
        d, rate, _ = by_key[(lang, i)]
        ok = d <= item['max_dur']
        if not ok: overflow = True
        print(f'  {i} start={item["start"]:5.1f}s dur={d:5.2f}s end={item["start"]+d:5.2f}s max={item["max_dur"]:.1f}s rate={rate} {"OK" if ok else "OVERFLOW"}')
    inputs, filters = [], []
    for i in range(len(SB[lang])):
        d, rate, p = by_key[(lang, i)]
        inputs += ['-i', p]
        filters.append(f'[{i}:a]aresample={SR},aformat=channel_layouts=stereo,adelay={int(SB[lang][i]["start"]*1000)}:all=1[n{i}]')
    filters.append(''.join(f'[n{i}]' for i in range(len(SB[lang]))) + f'amix=inputs={len(SB[lang])}:duration=longest:normalize=0,apad,atrim=0:{DUR}[out]')
    wav = os.path.join(OUT, f'narration-{lang}.wav')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', *inputs, '-filter_complex', ';'.join(filters), '-map', '[out]', '-ar', str(SR), '-ac', '2', wav], check=True)
    print('WROTE', wav)

for lang in ('zh', 'en'):
    out = os.path.join(OUT, f'soundtrack-{lang}.wav')
    fc = ('[0:a]volume=0.85[music];'
          '[1:a]asplit=2[n1][n2];'
          '[music][n2]sidechaincompress=threshold=0.045:ratio=4:attack=15:release=260[ducked];'
          '[ducked][n1]amix=inputs=2:duration=first:normalize=0,volume=3.5dB,alimiter=limit=0.95[out]')
    subprocess.run(['ffmpeg', '-v', 'error', '-y', '-i', music_path, '-i', os.path.join(OUT, f'narration-{lang}.wav'),
                    '-filter_complex', fc, '-map', '[out]', '-ar', str(SR), '-ac', '2', out], check=True)
    print('WROTE', out)

print('OVERFLOW_ANY=', overflow)
