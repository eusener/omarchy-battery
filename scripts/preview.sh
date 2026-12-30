#!/usr/bin/env bash
# Render one of the plugin's sections offscreen with the current theme.
# The panel itself needs layer shell, so its sections are drawn one by one.
# Usage: scripts/preview.sh Section.qml '{"property": "value"}' out.png
set -euo pipefail
project_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
section=$1 properties=$2 out=$(realpath -m "$3")
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir "$work/config"
for item in "${OMARCHY_PATH:-/usr/share/omarchy}"/shell/*; do
  [[ $(basename "$item") == shell.qml ]] || ln -s "$item" "$work/config/"
done
url=$(jq -Rn --arg path "$project_dir/$section" '"file://" + $path')
shot=$(jq -Rn --arg path "$out" '$path')
jq -e . <<<"$properties" >/dev/null
cat > "$work/config/shell.qml" <<QML
import QtQuick
import Quickshell
import qs.Commons
import qs.Commons as Commons
ShellRoot {
  id: root
  property var item
  property int step: 0
  FloatingWindow {
    implicitWidth: 460
    implicitHeight: 1200
    color: Commons.Color.background
    Rectangle {
      id: frame
      width: 460
      height: root.item ? root.item.implicitHeight + 32 : 100
      color: Commons.Color.background
      Item { id: host; x: 16; y: 16; width: 428; height: parent.height - 32 }
    }
  }
  Timer {
    interval: 500; repeat: true; running: true
    onTriggered: {
      if (root.step === 0) {
        var component = Qt.createComponent($url)
        if (component.status !== Component.Ready) { console.log("PREVIEW_ERROR " + component.errorString()); Qt.quit(); return }
        root.item = component.createObject(host, { width: 428 })
        // Set afterwards: initial properties would turn arrays into lists.
        var values = $properties
        for (var key in values) root.item[key] = values[key]
        root.item.foreground = Commons.Color.foreground
        root.item.fontFamily = Style.font.family
      } else if (root.step === 2) {
        frame.grabToImage(function(result) { result.saveToFile($shot); console.log("PREVIEW_SAVED"); Qt.quit() }, Qt.size(frame.width * 2, frame.height * 2))
      }
      root.step++
    }
  }
}
QML
QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software QT_QPA_PLATFORMTHEME= QT_STYLE_OVERRIDE= \
  timeout 20 quickshell -p "$work/config" --no-color >"$work/log" 2>&1 </dev/null || true
if grep -F -e PREVIEW_ERROR -e "$project_dir" "$work/log" | sort -u; then exit 1; fi
grep -q PREVIEW_SAVED "$work/log" || { tail -20 "$work/log"; exit 1; }
echo "$out"
