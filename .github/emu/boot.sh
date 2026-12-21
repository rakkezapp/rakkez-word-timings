#!/usr/bin/env bash
# Wait for a fully booted device before anything else. Kept in a file: a multi-line for-loop inline in
# the workflow's script: block came through sh as "end of file unexpected (expecting done)".
set -u
timeout 300 adb wait-for-device
i=0
while [ "$i" -lt 60 ]; do
  i=$((i + 1))
  BOOT=$(timeout 20 adb shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
  echo "boot check $i: [$BOOT]"
  if [ "$BOOT" = "1" ]; then break; fi
  sleep 5
done
timeout 30 adb shell getprop ro.build.version.release
adb shell input keyevent 82 >/dev/null 2>&1
exit 0
