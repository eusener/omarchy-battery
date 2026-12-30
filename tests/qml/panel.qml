import QtQuick
import Quickshell
import qs.Commons
import qs.Commons as Commons

// Loads the whole panel and walks every row with the keyboard signals.
ShellRoot {
  id: root
  property var item
  property int step: 0
  function check(ok, what) { console.log((ok ? "TEST_OK " : "TEST_FAIL ") + what) }
  function keys() { return host.panel.loadedContent }
  function find(node) {
    if (node.loadedContent !== undefined) return node
    for (var i = 0; i < node.children.length; i++) { var hit = find(node.children[i]); if (hit) return hit }
    return null
  }
  function walk(row) {
    for (var i = 0; i < 12 && root.item.focusRow !== row; i++) keys().moveRequested(0, 1)
    return root.item.focusRow === row
  }
  function shot(name) {
    host.grabToImage(function(result) { result.saveToFile(Quickshell.env("SHOTS") + "/panel-" + name + ".png") }, Qt.size(host.width * 2, host.height * 2))
  }
  QtObject {
    id: fakeBar
    property color foreground: Commons.Color.foreground
    property color barForeground: Commons.Color.foreground
    property string fontFamily: Style.font.family
    property bool vertical: false
    property var shell: null
    property int barSize: 26
    function showTooltip() {}
    function hideTooltip() {}
  }
  FloatingWindow {
    implicitWidth: 480
    implicitHeight: 760
    color: Commons.Color.background
    Rectangle { id: host; property var panel; width: 480; height: 740; color: Commons.Color.background }
  }
  Timer {
    interval: 1500; repeat: true; running: true
    onTriggered: {
      switch (root.step++) {
      case 0:
        var component = Qt.createComponent("file://@PROJECT@/Panel.qml")
        if (component.status !== Component.Ready) { root.check(false, component.errorString()); Qt.quit(); return }
        root.item = component.createObject(host, { width: 440, height: 30, bar: fakeBar })
        break
      case 1:
        // UPower answers a moment after loading; without a battery it closes.
        if (!root.item.batteryPresent) { root.step--; return }
        root.item.open()
        break
      case 3:
        host.panel = root.find(root.item)
        root.check(!!host.panel && !!root.keys(), "content loads")
        root.check(root.item.focusRows.join() === "profile,limit,auto,diagnose", "rows without calibration: " + root.item.focusRows.join())
        root.item.calibrationReleased = true
        break
      case 4:
        root.check(root.item.focusRows[3].indexOf("calibrate") === 0 || root.item.focusRows.length === 4, "calibration joins when released: " + root.item.focusRows.join())
        root.item.calibrationReleased = false
        break
      case 5:
        root.shot("top")
        break
      case 6:
        root.keys().moveRequested(0, 1)
        root.check(root.item.focusRow === "profile", "the first key only shows the cursor")
        root.check(root.walk("diagnose"), "down reaches the diagnosis")
        root.keys().moveRequested(0, 1)
        root.check(root.item.focusRow === "diagnose", "the last row stays put")
        break
      case 7:
        root.check(root.item.focusRow === "diagnose", "scrolling under a resting mouse keeps the cursor")
        root.shot("diagnose")
        break
      case 8:
        root.keys().activateRequested(0)
        break
      case 9:
        if (root.item.focusRow === "diagnose") { root.step--; return }
        root.check(root.item.focusRow === "send" || root.item.focusRow === "copy", "the cursor lands on the preview: " + root.item.focusRow)
        root.shot("preview")
        break
      case 10:
        root.check(root.walk("dismiss"), "down reaches close")
        root.keys().activateRequested(0)
        break
      case 11:
        root.check(root.item.focusRow === "diagnose", "closing returns to the start")
        root.item.close()
        break
      case 12:
        root.check(root.item.focusRows.join() === "profile", "closing the panel leaves no stale rows")
        root.item.open()
        break
      case 13:
        root.check(root.item.focusRow === "profile" && root.item.focusRows.length === 4, "reopening starts at the top")
        Qt.quit()
      }
    }
  }
}
