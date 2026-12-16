#!/usr/bin/env bash
set -euo pipefail
adb shell wm size 430x900
adb shell wm density 160
adb logcat -c
adb install -r build/HillbombMobileV2.apk
adb shell am start -n com.westhaven.hillbomb.v2/.MainActivity
ready=0
for i in $(seq 1 48); do
  logs="$(adb logcat -d -s HillbombV2:I AndroidRuntime:E chromium:E)"
  if grep -q 'HILLBOMB_FRAME_OK' <<<"$logs"; then ready=1;break;fi
  if grep -q 'FATAL EXCEPTION' <<<"$logs";then printf '%s\n' "$logs";exit 1;fi
  sleep 5
done
if [ "$ready" != 1 ]; then adb logcat -d -s HillbombV2:D AndroidRuntime:E chromium:E | tail -100;echo "Android game did not render";exit 1;fi
echo "ANDROID_BOOT_VERIFIED"
# Connect to the local emulator's WebView debugging target, find the actual
# rendered GAS control and send a touch sequence through Chromium's input API.
pid="$(adb shell pidof com.westhaven.hillbomb.v2 | tr -d '\r' | awk '{print $1}')"
adb forward tcp:9222 localabstract:webview_devtools_remote_"$pid"
node hillbomb-v2/android-drive.cjs
adb forward --remove tcp:9222
adb shell am force-stop com.westhaven.hillbomb.v2
