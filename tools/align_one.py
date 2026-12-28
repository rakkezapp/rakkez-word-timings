#!/usr/bin/env python3
"""Align one reciter's mp3quran surahs with quran-word-align and write per-surah JSON.

Resumable and idempotent: a surah already present in index.json (committed by the merge step)
or already on disk is skipped, so a failed reciter is re-run alone with the same command and
only the missing surahs are done again.

  python tools/align_one.py --reciter adel-kalbani
  python tools/align_one.py --reciter adel-kalbani --surahs 1,2,67
"""
import argparse, hashlib, json, os, shutil, subprocess, sys, tempfile, time, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUDIO = 'https://cdn.mp3quran.net/audio/%s/%s/%03d.mp3'
UA = {'User-Agent': 'rakkez-align/1.0 (+https://rakkez.app)'}


def audio_path(rec):
    return rec.get('r') or 'r1'


def audio_url(rec, surah):
    """The exact file the app streams: a full server template wins over the mp3quran slug."""
    if rec.get('server'):
        return rec['server'] + '%03d.mp3' % surah
    return AUDIO % (rec['slug'], audio_path(rec), surah)


def _dur(path):
    """Duration of an audio file in seconds, 0 when it cannot be read."""
    try:
        out = subprocess.run(['ffprobe', '-v', 'error', '-show_entries', 'format=duration',
                              '-of', 'csv=p=0', path], capture_output=True, text=True).stdout.strip()
        return float(out or 0)
    except Exception:
        return 0.0


def load_reciter(app_id):
    for r in json.load(open(os.path.join(ROOT, 'reciters.json'), encoding='utf-8')):
        if r['app_id'] == app_id:
            return r
    raise SystemExit('unknown reciter %r' % app_id)


def already_done(app_id):
    """Surahs the repository already has, from index.json."""
    path = os.path.join(ROOT, 'index.json')
    if not os.path.exists(path):
        return set()
    try:
        return set(json.load(open(path, encoding='utf-8')).get(app_id, []))
    except Exception:
        return set()


def download(url, dest, tries=4):
    last = None
    for attempt in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=180) as r, open(dest, 'wb') as f:
                shutil.copyfileobj(r, f)
            if os.path.getsize(dest) < 20000:
                raise IOError('short file %d bytes' % os.path.getsize(dest))
            return hashlib.sha256(open(dest, 'rb').read()).hexdigest()
        except Exception as e:
            last = e
            time.sleep(2 ** attempt * 3)
    raise IOError('download failed: %s (%s)' % (url, last))


def align(mp3, surah, workdir, tries=3, from_ayah=0):
    last = None
    cmd = ['quran-word-align', 'file', mp3, str(surah), '--format', 'json']
    if from_ayah:
        cmd += ['--from-ayah', str(from_ayah)]
    for attempt in range(tries):
        try:
            proc = subprocess.run(cmd, cwd=workdir, capture_output=True, text=True, timeout=3600)
            produced = None
            for name in ('%03d.json' % surah, '%d.json' % surah):
                cand = os.path.join(workdir, 'aligned', name)
                if os.path.exists(cand):
                    produced = cand
                    break
            if produced:
                data = json.load(open(produced, encoding='utf-8'))
                if not isinstance(data, dict) or not data:
                    raise IOError('empty alignment')
                return data
            last = (proc.stderr or proc.stdout or '')[-400:]
        except Exception as e:
            last = str(e)
        time.sleep(5 * (attempt + 1))
    raise RuntimeError('align failed for surah %d: %s' % (surah, last))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--reciter', required=True)
    ap.add_argument('--surahs', default='')
    ap.add_argument('--out', default=os.path.join(ROOT, 'out'))
    ap.add_argument('--from-ayah', type=int, default=0,
                    help='align from this ayah on and merge the result over the committed file')
    ap.add_argument('--cut-from-ms', type=int, default=0,
                    help='cut the audio at this position and align only the tail (times are shifted back)')
    args = ap.parse_args()

    rec = load_reciter(args.reciter)
    out_dir = os.path.join(args.out, rec['app_id'])
    os.makedirs(out_dir, exist_ok=True)
    done = already_done(rec['app_id'])
    wanted = ([int(x) for x in args.surahs.split(',') if x.strip()]
              or list(rec.get('surahs') or range(1, 115)))
    explicit = bool(args.surahs.strip())
    todo = wanted if explicit else [s for s in wanted
            if s not in done and not os.path.exists(os.path.join(out_dir, '%03d.json' % s))]
    print('%s: %d wanted, %d already present, %d to do' % (rec['app_id'], len(wanted), len(wanted) - len(todo), len(todo)), flush=True)

    hashes, failures = {}, []
    if os.path.exists(os.path.join(out_dir, 'audio.sha256.json')):
        hashes = json.load(open(os.path.join(out_dir, 'audio.sha256.json'), encoding='utf-8'))
    for i, surah in enumerate(todo, 1):
        work = tempfile.mkdtemp(prefix='align-')
        mp3 = os.path.join(work, '%03d.mp3' % surah)
        _t0 = time.time()
        try:
            digest = download(audio_url(rec, surah), mp3)
            source, offset = mp3, 0
            if args.cut_from_ms:
                offset = max(0, args.cut_from_ms - 2000)
                part = os.path.join(work, 'part.mp3')
                subprocess.run(['ffmpeg', '-v', 'error', '-y', '-ss', '%.3f' % (offset / 1000.0),
                                '-i', mp3, '-c', 'copy', part], check=True)
                source = part
                print('%s surah %d: aligning from %.2fs (%s)' % (
                    rec['app_id'], surah, offset / 1000.0, 'ayah %d' % args.from_ayah), flush=True)
            data = align(source, surah, work, from_ayah=args.from_ayah)
            if offset:
                data = {k: [[w[0], w[1] + offset, w[2] + offset, w[3]] for w in v] for k, v in data.items()}
            if args.from_ayah:
                base_path = os.path.join(ROOT, 'timings', rec['app_id'], '%03d.json' % surah)
                if os.path.exists(base_path):
                    base = json.load(open(base_path, encoding='utf-8'))
                    kept = {k: v for k, v in base.items() if int(k) < args.from_ayah}
                    new = {k: v for k, v in data.items() if int(k) >= args.from_ayah}
                    print('%s surah %d: kept %d ayahs, replaced %d' % (
                        rec['app_id'], surah, len(kept), len(new)), flush=True)
                    data = dict(kept, **new)
            with open(os.path.join(out_dir, '%03d.json' % surah), 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, separators=(',', ':'))
            hashes['%03d' % surah] = digest
            print('[%d/%d] %s surah %d ok (%d ayahs) %.1fs audio / %.1fs compute = %.1fx realtime' % (
                i, len(todo), rec['app_id'], surah, len(data), _dur(mp3),
                time.time() - _t0, (_dur(mp3) / max(time.time() - _t0, 0.001))), flush=True)
        except Exception as e:
            failures.append({'surah': surah, 'error': str(e)[:300]})
            print('[%d/%d] %s surah %d FAILED: %s' % (i, len(todo), rec['app_id'], surah, e), flush=True)
        finally:
            shutil.rmtree(work, ignore_errors=True)
        json.dump(hashes, open(os.path.join(out_dir, 'audio.sha256.json'), 'w'), indent=1, sort_keys=True)

    json.dump(failures, open(os.path.join(out_dir, 'failures.json'), 'w'), ensure_ascii=False, indent=1)
    print('%s: %d ok, %d failed' % (rec['app_id'], len(hashes), len(failures)), flush=True)
    if not todo:
        return 0
    return 0 if len(failures) < len(todo) else 1


if __name__ == '__main__':
    sys.exit(main())
