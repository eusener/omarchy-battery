#!/usr/bin/env bash
# Run the plugin's QML logic offscreen against fake commands and state.
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
shell_dir=${OMARCHY_PATH:-/usr/share/omarchy}/shell
if ! command -v quickshell >/dev/null || [[ ! -d $shell_dir ]]; then
  echo 'Quickshell or Omarchy unavailable: QML logic tests skipped.'
  exit 0
fi
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

run() {
  local name=$1 item
  rm -rf "$work/config"; mkdir -p "$work/config" "$work/bin" "$work/state/omarchy-battery"
  for item in "$shell_dir"/*; do
    [[ $(basename "$item") == shell.qml ]] || ln -s "$item" "$work/config/"
  done
  # The panel window needs layer shell; stand in for it so its content loads.
  rm "$work/config/Ui"; cp -r "$shell_dir/Ui" "$work/config/Ui"
  cp "$project_dir/tests/qml/KeyboardPanelStub.qml" "$work/config/Ui/KeyboardPanel.qml"
  sed "s|@PROJECT@|$project_dir|g" "$project_dir/tests/qml/$name.qml" > "$work/config/shell.qml"
  PATH="$work/bin:$PATH" XDG_STATE_HOME="$work/state" FAKE_LOG="$work/calls" FAKE_AGENT="$work/agent" SHOTS="$work" \
    QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QPA_PLATFORMTHEME= QT_STYLE_OVERRIDE= \
    timeout 60 quickshell -p "$work/config" --no-color >"$work/log" 2>&1 </dev/null || true
  if grep -E "TEST_FAIL|(WARN|ERROR).*$project_dir" "$work/log" || ! grep -q TEST_OK "$work/log"; then
    tail -20 "$work/log"; exit 1
  fi
}
expect_calls() {
  if [[ $(<"$work/calls") != "$1" ]]; then
    printf 'Expected calls:\n%s\nGot:\n%s\n' "$1" "$(<"$work/calls")"; exit 1
  fi
}

: > "$work/calls"
mkdir -p "$work/bin" "$work/state/omarchy-battery"
cat > "$work/bin/omarchy-battery-limit" <<'SH'
#!/bin/sh
[ "$1" = status ] && { echo off; exit; }
echo "$1" >> "$FAKE_LOG"
SH
chmod +x "$work/bin/omarchy-battery-limit"
entry='{"elapsed":3600,"start_percentage":90,"end_percentage":70}'
jq -n --argjson e "$entry" '{boot_id:"a",on_battery:false,ac_seconds:0,batteries:{BAT0:{id:"x"}},
  devices:{x:($e+{active:false,history:[$e,$e,$e]})}}' > "$work/state/omarchy-battery/usage-v2.json"
run limit_control
# Automatic picks on; by hand: off, then on from "once", and back from "once".
expect_calls $'on\noff\non\non'
echo 'QML charge limit logic: OK'

: > "$work/calls"
printf claude > "$work/agent"
printf '#!/bin/sh\ncat "$FAKE_AGENT"\n' > "$work/bin/omarchy-default-agent"
printf '#!/bin/sh\necho copied >> "$FAKE_LOG"\n' > "$work/bin/wl-copy"
cat > "$work/bin/omarchy-agent" <<'SH'
#!/bin/sh
echo "$1 $2 $3" >> "$FAKE_LOG"
printf %s "$4" > "$FAKE_LOG.prompt"
SH
chmod +x "$work"/bin/*
run diagnosis_control
# Copied once, sent once: only after confirming for the agent that is shown.
expect_calls $'copied\n--agent codex --prompt'
grep -o 'TEST_TEXT .*' "$work/log" | cut -d' ' -f2 | base64 -d | cmp - "$work/calls.prompt"
echo 'QML diagnosis logic: OK'

: > "$work/calls"
cat > "$work/bin/omarchy-battery-status" <<'SH'
#!/bin/sh
printf 'percentage\t77%%\nstate\tcharging\nlimit_supported\t1\nlimit_state\toff\nlimit_end\t80\nlimit_start\t75\n'
SH
# Nothing here may reach the real battery or ask for a password.
for command in pkexec systemd-run omarchy-powerprofiles-set; do
  printf '#!/bin/sh\necho %s >> "$FAKE_LOG"\nexit 126\n' "$command" > "$work/bin/$command"
done
chmod +x "$work"/bin/*
if compgen -G '/sys/class/power_supply/BAT*' >/dev/null; then
  run panel
  expect_calls ''
  [[ -z ${PANEL_SHOTS:-} ]] || cp "$work"/panel-*.png "$PANEL_SHOTS/"
  echo 'QML whole panel and keyboard: OK'
else
  echo 'No battery: whole panel test skipped.'
fi
