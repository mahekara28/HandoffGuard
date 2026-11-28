"""Clean the supplied take locally and build its narration timeline.

Usage: python scripts/prepare_voiceover.py /path/to/original-recording.opus
Requires ffmpeg. The original recording is never changed or copied into the repo.
"""
import json
from pathlib import Path
import subprocess
import sys

OUT = Path(__file__).resolve().parents[1] / 'docs/assets'
# Interior portions of measured pauses only; leave breathing room at each cut.
CUTS = [(0, .64), (8.88, 9.10), (14.08, 14.40), (19.18, 19.33),
        (28.75, 28.97), (38.03, 39.11), (46.78, 46.93), (48.83, 48.97)]
END = 60.72
LEAD = .18

def time_at(t):
    return LEAD + t - sum(max(0, min(t, b) - a) for a, b in CUTS)

def stamp(t):
    ms = round(t * 1000)
    return f'{ms//3600000:02}:{ms//60000%60:02}:{ms//1000%60:02}.{ms%1000:03}'

captions = [
 (.80, 3.38, 'An AI agent can finish its task'),
 (3.38, 5.98, 'and still hand the next agent the wrong instruction.'),
 (6.35, 8.75, '“Keep the deprecated API alias”'),
 (9.23, 10.35, 'becomes “remove it.”'),
 (10.52, 13.90, 'One changed word can undo the original requirement.'),
 (14.55, 16.36, 'I’m Mahek, and I built HandoffGuard'),
 (16.36, 18.90, 'to catch that drift before the next agent acts.'),
 (19.46, 22.64, 'Gemini compares the original instruction with the proposed handoff'),
 (22.64, 25.90, 'and flags conflicts, missing requirements, and ambiguity—'),
 (25.90, 28.55, 'with quotes a reviewer can inspect.'),
 (29.09, 32.08, 'The reviewer can approve, reject, or request clarification.'),
 (32.84, 34.56, 'Every edit creates a new revision,'),
 (34.56, 39.90, 'so an old approval cannot authorize a changed instruction.'),
 (40.36, 43.60, 'In this prototype, all five offline release checks pass.'),
 (43.94, 45.22, 'The changed handoff is held,'),
 (45.22, 48.60, 'and only the corrected, approved revision moves forward.'),
 (49.08, 51.34, 'The service runs locally, with a deployment path'),
 (51.34, 53.70, 'to Cloud Run, Firestore, and Gemini.'),
 (54.13, 56.62, 'The goal is simple: preserve the intent,'),
 (56.85, 58.34, 'make the evidence visible,'),
 (58.34, 60.52, 'and review the handoff before it becomes an action.'),
]

if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    keep, start = [], 0
    for a, b in CUTS:
        if a > start:
            keep.append((start, a))
        start = b
    keep.append((start, END))
    filters = [f'[0:a]atrim=start={a}:end={b},asetpts=PTS-STARTPTS[p{i}]'
               for i, (a, b) in enumerate(keep)]
    filters += [''.join(f'[p{i}]' for i in range(len(keep))) +
                f'concat=n={len(keep)}:v=0:a=1,highpass=f=80,lowpass=f=11500,'
                'afftdn=nf=-35:tn=1:nr=6,'
                'acompressor=threshold=0.16:ratio=2:attack=8:release=120:makeup=1.1,'
                'loudnorm=I=-16:TP=-1.5:LRA=7,aresample=48000,'
                f'adelay={round(LEAD*1000)}:all=1,afade=t=in:d=0.025,'
                'apad=whole_dur=60,atrim=end=60,afade=t=out:st=59.7:d=0.3[out]']
    subprocess.run(['ffmpeg', '-hide_banner', '-loglevel', 'error', '-y', '-i', sys.argv[1],
                    '-filter_complex', ';'.join(filters), '-map', '[out]',
                    '-c:a', 'aac', '-b:a', '192k', '-movflags', '+faststart',
                    str(OUT/'mahek-voiceover.m4a')], check=True)
    timeline = {
        'duration': 60,
        'scenes': [
            {'at': 0, 'scene': 0},
            {'at': time_at(14.45), 'scene': 6},
            {'at': time_at(19.35), 'scene': 1},
            {'at': time_at(32.55), 'scene': 2},
            {'at': time_at(40.15), 'scene': 4},
            {'at': time_at(43.8), 'scene': 3},
            {'at': time_at(48.98), 'scene': 5},
            {'at': time_at(53.95), 'scene': 7},
        ],
        'captions': [{'start': round(time_at(a), 3), 'end': round(time_at(b), 3), 'text': s}
                     for a, b, s in captions]
    }
    (OUT/'voiceover-timeline.json').write_text(json.dumps(timeline, indent=2)+'\n')
    (OUT/'narration.txt').write_text('\n\n'.join(f'{stamp(time_at(a))} — {s}' for a, _, s in captions)+'\n')
    (OUT/'captions.vtt').write_text('WEBVTT\n\n'+'\n\n'.join(
        f'{stamp(time_at(a))} --> {stamp(time_at(b))}\n{s}' for a, b, s in captions)+'\n')
    print(json.dumps(timeline['scenes'], indent=2))
