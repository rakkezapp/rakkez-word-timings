# Word timings for the reciters the published dataset does not cover

The published dataset (Hugging Face `voltarostudio/quran-word-timings-mp3quran`) already covers 47 of the
app's 62 mp3quran reciters. These 15 have no timings anywhere, and this repository aligns them on GitHub
Actions with `quran-word-align` (MIT, by Voltaro Studio).

| app id | mp3quran slug (what the app streams) | mp3quran id | name |
|---|---|---|---|
| `muhammad-luhaidan` | `muhammad-luhaidan` | 107 | محمد اللحيدان |
| `muhammad-jibreel` | `muhammad-jibreel` | 111 | محمد جبريل |
| `yousef-shoaey` | `yousef-shoaey` | 97 | يوسف الشويعي |
| `ahmad-suwailem` | `ahmad-suwailem` | 252 | أحمد السويلم |
| `mahmoud-rifai` | `mahmoud-rifai` | 165 | محمود الرفاعي |
| `nasser-asfour` | `nasser-asfour` | 248 | ناصر العصفور |
| `hatem-fareed-al-waer` | `hatem-waer` | 163 | حاتم فريد الواعر |
| `bader-al-turki` | `badr-turki` | 254 | بدر التركي |
| `haitham-al-jadaani` | `haitham-jadani` | 255 | هيثم الجدعاني |
| `islam-sobhi` | `islam-sobhi` | 253 | إسلام صبحي |
| `salman-al-otaibi` | `salman-otaibi` | 240 | سلمان العتيبي |
| `alwaleed-al-shamsan` | `waleed-shamsan` | 21188 | الوليد الشمسان |
| `abdullah-kamel` | `abdullah-kamel` | 267 | عبدالله كامل |
| `muhammad-muhaisni` | `muhammad-muhaisni` | 108 | محمد المحيسني |
| `adel-kalbani` | `adel-kalbani` | 160 | عادل الكلباني |

## What he has to do (nothing else)

1. Create a **public** repository, for example `rakkez-word-timings`, and push this folder to it.
   Public is what makes it free and gives the 4 vCPU / 16 GB runner. A private repository also works but
   draws on the 2000 free Linux minutes a month, and one full run costs about 1600 of them.
2. Actions tab → `align-word-timings` → **Run workflow**. Leave both inputs empty.
3. Wait. Then download the `merged-timings` artifact, or let the job commit `timings/`, `index.json`
   and `manifest.json` back to the repository (it needs `contents: write`, which the workflow asks for).

No secrets are needed. Nothing is uploaded anywhere except the artifacts.

## How it behaves

- One matrix job per reciter, up to 18 at once. Each job downloads that reciter's own mp3 from
  `https://cdn.mp3quran.net/audio/<slug>/r1/<NNN>.mp3`, aligns it, and keeps the audio's sha256.
- **Resumable and idempotent.** A surah already listed in `index.json` is skipped, so a failed reciter is
  re-run alone: Run workflow → `only = adel-kalbani`. Nothing is redone.
- One surah per alignment call, so a single bad file cannot lose a whole reciter; failures land in
  `failures.json` and the job continues.
- The merge job validates every file's shape before it is accepted, writes `timings/<reciter>/NNN.json` in
  the same shape as the published dataset, and records each surah's audio sha256 in `manifest.json` so the
  app can refuse timings that do not belong to the file it is about to play.
- A weekly schedule re-runs it as a safety net; when everything is merged it exits immediately.

## What it costs (measured, not assumed)

From `audio-sha256.csv` of the published dataset, a full 114-surah khatma is a median **26.8 hours** of audio
(range 7.8 to 75.2 across the 139 published recitations). So:

- 15 reciters ≈ **402 hours** of audio.
- At the aligner's assumed 15x realtime: **26.8 hours of single-core compute**, i.e. about **107 minutes
  per reciter job**. With 18 jobs running at once the wall clock is about **1.8 hours**.
- If the real rate is 10x, that becomes 40 hours single-core and 161 minutes per job; at 20x, 20 hours and
  80 minutes. The first run measures it: each job prints per-surah progress and its own elapsed time.
- A per-reciter job at 107 minutes sits well inside the 340-minute job timeout; the slowest published
  khatma (75 hours of audio) would be 300 minutes at 15x, which is why the timeout is not tighter.

## After the run

`tools/push_to_worker.py` uploads the merged store to the Worker route the app reads, using the existing
`RAKKEZ_QTIME_TOKEN`. It is deliberately not part of CI: the token stays out of the repository.
