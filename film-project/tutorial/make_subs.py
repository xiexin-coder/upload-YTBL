#!/usr/bin/env python3
"""Build subtitles from narration.json + measured mp3 durations."""
import json, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SB = json.load(open(os.path.join(HERE, 'narration.json'), encoding='utf-8'))


def dur(path):
    return float(subprocess.check_output(
        ['ffprobe', '-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', path], text=True).strip())


subs = {}
for lang in ('zh', 'en'):
    rows = []
    items = SB[lang]
    for i, it in enumerate(items):
        d = dur(os.path.join(HERE, 'audio', 'narration', f'{lang}-{i:02d}.mp3'))
        s = it['start']
        nxt = items[i + 1]['start'] if i + 1 < len(items) else 60.0
        e = min(s + d + 0.32, nxt - 0.12, 59.9)
        rows.append({'s': round(s, 3), 'e': round(e, 3), 'text': it['text']})
    subs[lang] = rows
    print(lang, [f"{r['s']:.1f}-{r['e']:.1f} ({len(r['text'])})" for r in rows])

with open(os.path.join(HERE, 'subs.js'), 'w', encoding='utf-8') as f:
    f.write('window.__subs = ' + json.dumps(subs, ensure_ascii=False, indent=1) + ';\n')
print('WROTE subs.js')
