import QtQuick
import Quickshell

// Drives LimitControl against a fake omarchy-battery-limit.
ShellRoot {
  id: root
  property var item
  property string mode: "manual"
  property int step: 0
  function check(ok, what) { console.log((ok ? "TEST_OK " : "TEST_FAIL ") + what) }
  Item { id: host }
  Timer {
    interval: 600; repeat: true; running: true
    onTriggered: {
      switch (root.step++) {
      case 0:
        var component = Qt.createComponent("file://@PROJECT@/LimitControl.qml")
        if (component.status !== Component.Ready) { root.check(false, component.errorString()); Qt.quit(); return }
        root.item = component.createObject(host)
        root.item.mode = Qt.binding(function() { return root.mode })
        root.item.modeRequested.connect(function(mode) { root.mode = mode })
        break
      case 1:
        root.item.tick()
        break
      case 2:
        root.check(root.item.decision === null, "nothing decided on install")
        console.log("TEST_MARK installed")
        root.item.activate("auto")
        break
      case 3:
        root.check(root.item.automatic, "automatic mode is on")
        root.check(root.item.decision && root.item.decision.reason === "light", "the reason is reported")
        root.item.limitState = "on"
        root.item.activate("limit")
        break
      case 4:
        root.check(root.mode === "manual", "a manual change ends the automatic mode")
        root.check(root.item.decision === null, "the reason goes away")
        root.item.limitState = "once"
        root.item.activate("limit")
        break
      case 5:
        root.item.activate("once")
        break
      case 6:
        Qt.quit()
      }
    }
  }
}
