# Prepares the game's songs (music/<level id>.mp3) from original downloads, and prints the TRACKS table
# for index.html.
#
#   python3 tools/make_music.py tools/music.json <folder with the originals>            # every song
#   python3 tools/make_music.py tools/music.json <folder with the originals> neon sky   # just these
#
# Needs ffmpeg, and Python with numpy, librosa and soundfile (pip install numpy librosa soundfile).
# tools/music.json lists each level's original file, title and composer. Set "whole": true for a file
# that is already made to loop end to end; otherwise a loop is found inside the song.
#
# For each song this:
#   - finds a loop: two points a whole number of beats apart where the music matches, after any intro and
#     before any fade-out, preferring long loops so the repetition is less noticeable
#   - bakes the seam into the file: the stretch around the loop end is replaced by a copy of the stretch around
#     the loop start (crossfaded in), so the jump back is exact and click-free, even if a browser's MP3 decoder
#     shifts the audio by a few milliseconds
#   - makes the loop a whole number of MP3 granules (576 samples), so both copies of the seam are compressed
#     identically and stay exact after encoding
#   - levels every song to the same loudness (-16 LUFS) and encodes a ~1.3 MB MP3
import json, os, subprocess, sys, tempfile
import numpy as np, librosa, soundfile

SR = 44100
GUARD, XFADE, PAD = 0.12, 0.25, 0.6      # seconds: exact copy before the seam, crossfade before that, tail after it
TARGET_LUFS, MAX_LOOP = -16.0, 125.0
GRANULE = 576


def decode(path):
    raw = subprocess.run(['ffmpeg', '-v', 'quiet', '-i', path, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).copy()


def beat_times(mono):
    y = librosa.resample(mono, orig_sr=SR, target_sr=22050)
    _, frames = librosa.beat.beat_track(y=y, sr=22050, hop_length=256)
    return librosa.frames_to_time(frames, sr=22050, hop_length=256)


def features(mono):
    y = librosa.resample(mono, orig_sr=SR, target_sr=22050)
    mel = librosa.power_to_db(librosa.feature.melspectrogram(y=y, sr=22050, hop_length=512, n_mels=48))
    chroma = librosa.feature.chroma_stft(y=y, sr=22050, hop_length=512)
    return mel, chroma, 22050 / 512


def similarity(F, a, b, half):
    if min(a, b) - half < 0 or max(a, b) + half > F.shape[1]:
        return -1
    A = F[:, a - half:a + half].ravel(); B = F[:, b - half:b + half].ravel()
    A = A - A.mean(); B = B - B.mean()
    return float(A @ B / (np.linalg.norm(A) * np.linalg.norm(B) + 1e-9))


def usable_range(mono):
    # from the end of any silent lead-in to the start of any fade-out
    hop = 1024
    db = 20 * np.log10(np.sqrt(np.convolve(mono ** 2, np.ones(hop) / hop, mode='same')[::hop] + 1e-12))
    body = np.median(db[len(db) // 5: 4 * len(db) // 5])
    loud = np.where(db > body - 5)[0]
    return loud[0] * hop / SR, min((loud[-1] + 1) * hop / SR, len(mono) / SR)


def find_loop(x):
    mono = x.mean(axis=1)
    beats = beat_times(mono)
    start, end = usable_range(mono)
    mel, chroma, fps = features(mono)
    half = int(1.5 * fps)
    starts = [t for t in beats if start + 0.5 <= t <= start + 24]
    if not starts:
        raise RuntimeError('no beats found near the start')
    ends = [t for t in beats if t <= min(end - 1.6, starts[0] + MAX_LOOP + 1)]
    min_len = 20 if end - start < 70 else 48       # a long song should loop a long stretch, not one phrase
    best = None
    for ls in starts:
        for le in ends:
            if le - ls < min_len:
                continue
            a, b = int(ls * fps), int(le * fps)
            score = similarity(mel, a, b, half) + similarity(chroma, a, b, half) + 0.15 * min(le - ls, MAX_LOOP) / MAX_LOOP
            if best is None or score > best[0]:
                best = (score, ls, le)
    if best is None:
        raise RuntimeError('no loop found')
    score, ls, le = best
    # to the sample: move the end (keeping the loop a whole number of granules) to where the waveform best
    # lines up with the start
    i0, i1 = int(ls * SR), int(le * SR)
    w, r = int(0.4 * SR), int(0.02 * SR)
    ref = mono[i0 - w:i0 + w]
    shifts = [d for d in range(-r, r + 1) if (i1 + d - i0) % GRANULE == 0]
    i1 += shifts[int(np.argmax([float(ref @ mono[i1 + d - w:i1 + d + w]) for d in shifts]))]
    return i0, i1, score


def bake(x, i0, i1):
    # out[i1 + t] == x[i0 + t] for t in [-GUARD, PAD]; before that, an equal-power crossfade into it
    g, f, p = int(GUARD * SR), int(XFADE * SR), int(PAD * SR)
    out = x[:i1 + p].copy()
    if len(out) < i1 + p:
        out = np.vstack([out, np.zeros((i1 + p - len(out), 2), np.float32)])
    a = i1 - g - f
    ang = np.linspace(0, np.pi / 2, f)[:, None]
    out[a:a + f] = x[a:a + f] * np.cos(ang) + x[i0 - g - f:i0 - g] * np.sin(ang)
    out[i1 - g:i1 + p] = x[i0 - g:i0 + p]
    return out


def whole_file_loop(x, lead=1.0):
    # leading digital silence would make every pass of the loop that much too long
    nz = np.where(np.abs(x).max(axis=1) > 1e-4)[0]
    if len(nz) and nz[0] > 0:
        x = x[nz[0]:]
    # stretch by a hair (under 0.1%: a couple of cents of pitch) to a whole number of granules; three copies
    # are resampled end to end and the middle one kept, so the join stays seamless
    n = len(x); n2 = int(round(n / GRANULE)) * GRANULE
    if n2 != n:
        st = librosa.resample(np.vstack([x, x, x]).T, orig_sr=n, target_sr=n2, res_type='soxr_vhq').T
        x = np.ascontiguousarray(st[n2:2 * n2], dtype=np.float32)
    # append the start again; the loop runs from `lead` seconds in, round to the same point in the copy
    i0, p = int(lead * SR), int(PAD * SR)
    return np.vstack([x, x[:i0 + p]]), i0, len(x) + i0


def loudness(x, tmp):
    path = os.path.join(tmp, 'measure.wav')
    soundfile.write(path, x, SR, subtype='FLOAT')
    err = subprocess.run(['ffmpeg', '-v', 'info', '-nostats', '-i', path, '-af', 'ebur128', '-f', 'null', '-'],
                         capture_output=True, text=True).stderr
    return float(err[err.rfind('Summary:'):].split('I:')[1].split('LUFS')[0])


def main():
    spec_path, src_dir, only = sys.argv[1], sys.argv[2], sys.argv[3:]
    spec = [t for t in json.load(open(spec_path)) if not only or t['id'] in only]
    out_dir = os.path.join(os.path.dirname(os.path.abspath(spec_path)), '..', 'music')
    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for t in spec:
            x = decode(os.path.join(src_dir, t['src']))
            if t.get('whole'):
                y, i0, i1 = whole_file_loop(x)
                how = 'whole file'
            else:
                i0, i1, score = find_loop(x)
                y = bake(x, i0, i1)
                how = f'found loop (match {score:.2f})'
            lufs = loudness(y[:i1], tmp)
            y = y * 10 ** ((TARGET_LUFS - lufs) / 20)
            k = 0.89                                   # soft-limit the rare peaks above -1 dBFS
            over = np.abs(y) > k
            y[over] = np.sign(y[over]) * (k + (1 - k) * np.tanh((np.abs(y[over]) - k) / (1 - k)))
            wav = os.path.join(tmp, 'song.wav')
            soundfile.write(wav, y, SR, subtype='PCM_16')
            mp3 = os.path.join(out_dir, t['id'] + '.mp3')
            subprocess.run(['ffmpeg', '-v', 'quiet', '-y', '-i', wav, '-c:a', 'libmp3lame', '-q:a', '5', mp3], check=True)
            print(f"{t['id']:10} {how:24} loop {i0 / SR:6.2f}-{i1 / SR:6.2f}s  was {lufs:5.1f} LUFS  "
                  f"{os.path.getsize(mp3) / 1e6:4.2f} MB", file=sys.stderr)
            q = lambda v: "'" + v.replace("'", "\\'") + "'"
            rows.append(f"  {t['id'] + ':':11} {{ title: {q(t['title'])}, by: {q(t['by'])}, loop: [{i0}, {i1}] }},")
    print('\n'.join(rows))


main()
