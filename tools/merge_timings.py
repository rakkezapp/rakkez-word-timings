#!/usr/bin/env python3
"""Merge alignment artifacts into the timings store the app and the Worker read.

Input: every artifact unpacked under --artifacts as <reciter>/NNN.json.
Output: timings/<reciter>/NNN.json (same shape as the published dataset), index.json,
and manifest.json carrying each surah's audio sha256 so the app can refuse timings that do not
belong to the file it is about to play.
"""
import argparse, json, os, shutil, sys

def valid(data):
    if not isinstance(data, dict) or not data:
        return False
    for ayah, words in data.items():
        if not isinstance(words, list) or not words:
            return False
        for w in words:
            if not (isinstance(w, list) and len(w) == 4):
                return False
    return True

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--artifacts', default='artifacts')
    ap.add_argument('--out', default='timings')
    ap.add_argument('--root', default='.')
    args = ap.parse_args()

    index_path = os.path.join(args.root, 'index.json')
    index = {}
    if os.path.exists(index_path):
        index = json.load(open(index_path, encoding='utf-8'))
    manifest_path = os.path.join(args.root, 'manifest.json')
    manifest = json.load(open(manifest_path, encoding='utf-8')) if os.path.exists(manifest_path) else {}

    added = rejected = 0
    for reciter in sorted(os.listdir(args.artifacts)):
        src = os.path.join(args.artifacts, reciter)
        if not os.path.isdir(src):
            continue
        dst = os.path.join(args.out, reciter)
        os.makedirs(dst, exist_ok=True)
        hashes = {}
        hpath = os.path.join(src, 'audio.sha256.json')
        if os.path.exists(hpath):
            hashes = json.load(open(hpath, encoding='utf-8'))
        surahs = set(index.get(reciter, []))
        for name in sorted(os.listdir(src)):
            if not name.endswith('.json') or name in ('audio.sha256.json', 'failures.json'):
                continue
            try:
                data = json.load(open(os.path.join(src, name), encoding='utf-8'))
            except Exception:
                rejected += 1
                continue
            if not valid(data):
                rejected += 1
                continue
            shutil.copyfile(os.path.join(src, name), os.path.join(dst, name))
            surahs.add(int(name[:3]))
            added += 1
        index[reciter] = sorted(surahs)
        manifest.setdefault(reciter, {})
        manifest[reciter]['audio_sha256'] = hashes
        manifest[reciter]['surahs'] = len(surahs)

    json.dump(index, open(index_path, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    json.dump(manifest, open(manifest_path, 'w', encoding='utf-8'), indent=1, sort_keys=True)
    print('merged %d files, rejected %d, %d reciters, %d surahs total'
          % (added, rejected, len(index), sum(len(v) for v in index.values())))
    return 0

if __name__ == '__main__':
    sys.exit(main())
