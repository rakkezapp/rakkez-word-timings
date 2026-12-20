#!/usr/bin/env python3
"""Push the merged timings store to the Worker route the app reads.

Reads timings/<reciter>/NNN.json plus manifest.json and POSTs them with the qtime token.
The token never goes in the repository: pass it with --token-file or RAKKEZ_QTIME_TOKEN.

  python tools/push_to_worker.py --base https://rakkez-telemetry.<account>.workers.dev \
      --token-file /path/to/rakkez-qtime-token [--only adel-kalbani] [--dry-run]
"""
import argparse, json, os, sys, urllib.request

def post(url, payload, token, timeout=120):
    body = json.dumps(payload, ensure_ascii=False).encode('utf-8')
    req = urllib.request.Request(url, data=body, method='POST', headers={
        'Content-Type': 'application/json',
        'Authorization': 'Bearer ' + token,
        'User-Agent': 'rakkez-push/1.0',
    })
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.status, r.read()[:300]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', required=True)
    ap.add_argument('--token-file', default='')
    ap.add_argument('--only', default='')
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()

    token = os.environ.get('RAKKEZ_QTIME_TOKEN', '')
    if not token and args.token_file:
        token = open(args.token_file, encoding='utf-8').read().strip()
    if not token and not args.dry_run:
        raise SystemExit('no token: pass --token-file or set RAKKEZ_QTIME_TOKEN')

    manifest_path = os.path.join('manifest.json')
    manifest = json.load(open(manifest_path, encoding='utf-8')) if os.path.exists(manifest_path) else {}
    only = {x.strip() for x in args.only.split(',') if x.strip()}

    sent = failed = 0
    for reciter in sorted(os.listdir('timings')):
        if only and reciter not in only:
            continue
        folder = os.path.join('timings', reciter)
        if not os.path.isdir(folder):
            continue
        hashes = manifest.get(reciter, {}).get('audio_sha256', {})
        for name in sorted(os.listdir(folder)):
            if not name.endswith('.json'):
                continue
            surah = int(name[:3])
            payload = {
                'reciter': reciter,
                'surah': surah,
                'audio_sha256': hashes.get('%03d' % surah, ''),
                'words': json.load(open(os.path.join(folder, name), encoding='utf-8')),
            }
            if args.dry_run:
                print('would push', reciter, surah, len(payload['words']), 'ayahs')
                sent += 1
                continue
            try:
                status, body = post(args.base.rstrip('/') + '/?action=qtime_put', payload, token)
                if status == 200:
                    sent += 1
                else:
                    failed += 1
                    print('rejected', reciter, surah, status, body[:120])
            except Exception as e:
                failed += 1
                print('failed', reciter, surah, e)
    print('pushed %d, failed %d' % (sent, failed))
    return 0 if failed == 0 else 1

if __name__ == '__main__':
    sys.exit(main())
