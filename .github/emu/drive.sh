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
  *)
    echo "unknown scenario $SCENARIO" >&2
    exit 2
    ;;
esac
