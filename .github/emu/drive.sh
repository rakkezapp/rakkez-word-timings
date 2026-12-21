#!/usr/bin/env bash
# Drives the installed Rakkez app on an emulator with adb: taps by fraction of the screen,
# a screenshot after every step, and a fast burst of screenshots around the step under study.
set -u
OUT=${OUT:-out}
SCENARIO=${1:-probe}
mkdir -p "$OUT"

SIZE=$(adb shell wm size | tail -1 | sed 's/.*: //' | tr -d '\r')
W=${SIZE%x*}; H=${SIZE#*x}
echo "screen ${W}x${H} scenario ${SCENARIO}" | tee "$OUT/meta.txt"

shot() { timeout 30 adb exec-out screencap -p > "$OUT/$1.png" 2>/dev/null; echo "shot $1 $(stat -c%s "$OUT/$1.png" 2>/dev/null || echo 0) bytes"; }
tapf() { local x=$(( ${1%.*} * W / 1000 )) y=$(( ${2%.*} * H / 1000 )); adb shell input tap "$x" "$y"; echo "tap $1,$2 -> $x,$y"; }
burst() { local n=${2:-10} i=0; while [ "$i" -lt "$n" ]; do shot "$1-f$i"; sleep 0.15; i=$((i+1)); done; }
wait() { sleep "$1"; }

case "$SCENARIO" in
  probe)
    wait 6;  shot 01-boot
    wait 10; shot 02-after16
    wait 10; shot 03-after26
    adb shell dumpsys window 2>/dev/null | grep -E 'mCurrentFocus|mFocusedApp' > "$OUT/focus.txt" || true
    ;;
  verify)
    # Bottom-space check with real touch input: Android treats adb taps as real input, which the page's
    # own player needs before it will start audio.
    wait 6;  shot 01-boot
    tapf 610 925; wait 3; shot 02-quran
    tapf 500 660; wait 6; shot 03-after-play
    tapf 831 925; wait 3; shot 04-settings-top
    adb shell input swipe 540 1800 540 700 300; wait 1
    adb shell input swipe 540 1800 540 700 300; wait 1
    adb shell input swipe 540 1800 540 700 300; wait 2
    shot 05-settings-bottom
    tapf 390 925; wait 3; shot 06-stats
    adb shell input swipe 540 1800 540 700 300; wait 1
    adb shell input swipe 540 1800 540 700 300; wait 2
    shot 07-stats-bottom
    ;;
  reader)
    wait 4; tapf 610 925; wait 3
    tapf 500 450; wait 3; shot r1-after-card-tap
    adb shell input swipe 540 1500 540 800 250; wait 1
    tapf 500 400; wait 2; shot r2-ayah-tap
    tapf 500 560; wait 2; shot r3-tafsir
    ;;
  adhkar)
    wait 4; tapf 610 925; wait 3
    tapf 830 212; wait 3; shot a1-adhkar
    tapf 500 212; wait 3; shot a2-wird
    ;;
  onboarding)
    adb shell pm clear com.rakkez.app; wait 2
    adb shell am start -n com.rakkez.app/.MainActivity; wait 6; shot o1-first
    wait 5; shot o2-second
    wait 6; shot o3-third
    ;;
  downloads)
    wait 4; tapf 610 925; wait 3
    tapf 500 790; wait 3; shot d1-start
    wait 5; shot d2-progress
    tapf 500 790; wait 2; shot d3-cancel
    ;;
  offline)
    adb shell svc wifi disable; adb shell svc data disable; wait 2
    tapf 610 925; wait 4; shot f1-quran-offline
    tapf 500 660; wait 6; shot f2-play-offline
    adb shell svc wifi enable; adb shell svc data enable
    ;;
  background)
    wait 4; tapf 610 925; wait 3; tapf 500 660; wait 6
    adb shell input keyevent KEYCODE_HOME; wait 3; shot b1-home
    adb shell cmd statusbar expand-notifications; wait 2; shot b2-notification
    ;;
  *)
    echo "unknown scenario $SCENARIO" >&2
    exit 2
    ;;
esac
