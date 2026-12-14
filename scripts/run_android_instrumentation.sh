#!/usr/bin/env bash
# Run the complete Android instrumentation suite on the pinned API 33 image.
set -Eeuo pipefail

SDK_ROOT="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"
if [[ -z "$SDK_ROOT" ]]; then
  echo "ANDROID_HOME or ANDROID_SDK_ROOT must point to the installed Android SDK." >&2
  exit 2
fi
export ANDROID_HOME="$SDK_ROOT"
export ANDROID_SDK_ROOT="$SDK_ROOT"

AVD_NAME="glafira-api33-google-apis-x86_64"
SYSTEM_IMAGE="system-images;android-33;google_apis;x86_64"
AVDMANAGER="$SDK_ROOT/cmdline-tools/latest/bin/avdmanager"
EMULATOR="$SDK_ROOT/emulator/emulator"
ADB="$SDK_ROOT/platform-tools/adb"
RUNNER_TEMP="${RUNNER_TEMP:-${TMPDIR:-/tmp}}"
EMULATOR_LOG="$RUNNER_TEMP/glafira-api33-emulator.log"
LOGCAT_LOG="$RUNNER_TEMP/glafira-api33-logcat.txt"
EMULATOR_PID=""

mkdir -p "$RUNNER_TEMP"
: > "$EMULATOR_LOG"

capture_failure_diagnostics() {
  if [[ -s "$EMULATOR_LOG" ]]; then
    tail -n 3000 "$EMULATOR_LOG" > "$RUNNER_TEMP/glafira-api33-emulator-tail.log"
  fi
  if [[ -x "$ADB" ]] && timeout --kill-after=5s 5 "$ADB" get-state >/dev/null 2>&1; then
    timeout --kill-after=5s 15 "$ADB" logcat -d -v threadtime -t 10000 > "$LOGCAT_LOG" 2>&1 || true
  fi
}

emulator_process_is_running() {
  [[ -n "$EMULATOR_PID" ]] || return 1
  local process_state
  process_state="$(ps -o stat= -p "$EMULATOR_PID" 2>/dev/null | tr -d '[:space:]')"
  [[ -n "$process_state" && "$process_state" != Z* ]]
}

cleanup() {
  local status=$?
  trap - EXIT

  if [[ $status -ne 0 ]]; then
    capture_failure_diagnostics
  fi

  if [[ -n "$EMULATOR_PID" ]]; then
    if emulator_process_is_running; then
      if ! timeout --kill-after=10s 60 "$ADB" emu kill >/dev/null 2>&1; then
        echo "Emulator did not accept the bounded shutdown command." >&2
        if [[ $status -eq 0 ]]; then status=1; fi
      fi

      for _ in $(seq 1 30); do
        if ! emulator_process_is_running; then
          break
        fi
        sleep 1
      done

      if emulator_process_is_running; then
        echo "Emulator did not exit within 30 seconds; sending SIGTERM." >&2
        kill -TERM "$EMULATOR_PID" 2>/dev/null || true
        if [[ $status -eq 0 ]]; then status=1; fi
        for _ in $(seq 1 5); do
          if ! emulator_process_is_running; then
            break
          fi
          sleep 1
        done
      fi

      if emulator_process_is_running; then
        echo "Emulator ignored SIGTERM; sending SIGKILL." >&2
        kill -KILL "$EMULATOR_PID" 2>/dev/null || true
        for _ in $(seq 1 5); do
          if ! emulator_process_is_running; then
            break
          fi
          sleep 1
        done
      fi
    fi

    if ! emulator_process_is_running; then
      if ! wait "$EMULATOR_PID"; then
        if [[ $status -eq 0 ]]; then status=1; fi
      fi
    else
      echo "Emulator process remains after bounded forced termination." >&2
      if [[ $status -eq 0 ]]; then status=1; fi
    fi
  fi

  exit "$status"
}
trap cleanup EXIT

for tool in "$AVDMANAGER" "$EMULATOR" "$ADB"; do
  if [[ ! -x "$tool" ]]; then
    echo "Required Android SDK tool is missing: $tool" >&2
    exit 2
  fi
done

printf 'no\n' | timeout --kill-after=10s 120 "$AVDMANAGER" create avd \
  --name "$AVD_NAME" \
  --package "$SYSTEM_IMAGE" \
  --device pixel_2 \
  --force

timeout --kill-after=5s 15 "$ADB" start-server
nohup "$EMULATOR" \
  -avd "$AVD_NAME" \
  -no-window \
  -no-audio \
  -no-boot-anim \
  -no-snapshot \
  -wipe-data \
  -gpu swiftshader \
  -accel auto \
  > "$EMULATOR_LOG" 2>&1 &
EMULATOR_PID=$!

BOOT_DEADLINE=$((SECONDS + 300))
while true; do
  boot_completed=""
  if boot_completed="$(timeout --kill-after=5s 10 "$ADB" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')"; then
    if [[ "$boot_completed" == "1" ]]; then
      break
    fi
  fi
  if ! emulator_process_is_running; then
    echo "Android emulator exited before completing boot." >&2
    exit 1
  fi
  if (( SECONDS >= BOOT_DEADLINE )); then
    echo "Android API 33 emulator did not finish booting within 300 seconds." >&2
    exit 1
  fi
  sleep 5
done

timeout --kill-after=5s 15 "$ADB" shell settings put global window_animation_scale 0
timeout --kill-after=5s 15 "$ADB" shell settings put global transition_animation_scale 0
timeout --kill-after=5s 15 "$ADB" shell settings put global animator_duration_scale 0
timeout --kill-after=5s 15 "$ADB" shell settings put system screen_off_timeout 1800000
timeout --kill-after=5s 15 "$ADB" shell input keyevent 82

cd "$(dirname "${BASH_SOURCE[0]}")/../apps/android"

# Install both APKs exactly once. Persistence verification must span a host-issued
# force-stop without Gradle reinstalling either APK between the two test classes.
timeout --kill-after=15s 120 ./gradlew --no-daemon --stacktrace \
  :app:installDebug :app:installDebugAndroidTest

INSTRUMENTATION_RUNNER="com.glafira.mobile.test/androidx.test.runner.AndroidJUnitRunner"
# The 1200-second budget covers the complete instrumentation sequence, not
# each class invocation independently.
INSTRUMENTATION_DEADLINE=$((SECONDS + 1200))
remaining_instrumentation_seconds() {
  local remaining=$((INSTRUMENTATION_DEADLINE - SECONDS))
  if (( remaining <= 0 )); then
    return 124
  fi
  printf '%s' "$remaining"
}

run_instrumentation() {
  local filter_name="$1"
  local filter_value="$2"
  local output
  local remaining
  if ! remaining="$(remaining_instrumentation_seconds)"; then
    echo "Android instrumentation exceeded its 1200-second suite deadline." >&2
    return 124
  fi
  if ! output="$(timeout --kill-after=15s "$remaining" "$ADB" shell am instrument -w \
    -e "$filter_name" "$filter_value" "$INSTRUMENTATION_RUNNER" 2>&1)"; then
    printf '%s\n' "$output"
    return 1
  fi
  printf '%s\n' "$output"
  # AndroidJUnitRunner uses Activity.RESULT_OK (-1) when the runner
  # completes. Individual test failures are reported separately in the stream.
  if grep -Eq 'INSTRUMENTATION_FAILED|INSTRUMENTATION_STATUS_CODE: -2|FAILURES!!!|Tests run: [0-9]+, Failures: [1-9]' <<< "$output"; then
    return 1
  fi
  grep -q 'INSTRUMENTATION_CODE: -1' <<< "$output"
}

run_instrumentation notClass \
  "com.glafira.mobile.PersistedStateSeedTest,com.glafira.mobile.PersistedStateVerifyTest"
run_instrumentation class "com.glafira.mobile.PersistedStateSeedTest"
remaining="$(remaining_instrumentation_seconds)" || {
  echo "Android instrumentation exceeded its 1200-second suite deadline." >&2
  exit 124
}
force_stop_timeout="$remaining"
if (( force_stop_timeout > 15 )); then
  force_stop_timeout=15
fi
timeout --kill-after=5s "$force_stop_timeout" "$ADB" shell am force-stop com.glafira.mobile
run_instrumentation class "com.glafira.mobile.PersistedStateVerifyTest"

echo "Android API 33 instrumentation suite completed successfully."
