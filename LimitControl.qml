import QtQuick
import Quickshell.Io

// Runs the charge limit commands. Owns no hardware state: `limitState` comes
// from omarchy-battery-status, so a refused change never looks applied.
Item {
  id: control
  property string limitState: "off"
  property string mode: "manual"
  property var decision: null
  property bool failed: false
  // A calibration needs the full charge; the limit comes back when it ends.
  property bool locked: false
  readonly property bool automatic: mode === "auto"
  readonly property bool busy: locked || limitProc.running
  signal modeRequested(string mode)
  signal changed()
  visible: false

  // Nothing runs until the user picks automatic: the default mode is manual.
  onModeChanged: Qt.callLater(evaluate)

  function evaluate() {
    if (policyProc.running) { policyProc.pending = true; return }
    policyProc.command = ["python3", Qt.resolvedUrl("limit.py").toString().replace(/^file:\/\//, ""), "--mode", mode]
    policyProc.running = true
  }

  // Called after every usage reading; limit.py decides if the moment matters.
  function tick() { if (automatic) evaluate() }

  function activate(row) {
    if (locked && row !== "auto") return
    if (row === "auto") modeRequested(automatic ? "manual" : "auto")
    else if (row === "once") setLimit(limitState === "once" ? "on" : "once")
    else if (row === "limit") {
      // Choosing by hand is a decision the automatic mode should not undo.
      if (automatic) modeRequested("manual")
      setLimit(limitState === "on" ? "off" : "on")
    }
  }

  function setLimit(action) {
    if (limitProc.running) return
    failed = false
    limitProc.command = ["omarchy-battery-limit", action]
    limitProc.running = true
  }

  Process {
    id: limitProc
    onExited: function(exitCode) {
      control.failed = exitCode !== 0
      control.changed()
    }
  }

  Process {
    id: policyProc
    property bool pending: false
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try {
          var result = JSON.parse(text)
          control.decision = result.decision
          if (result.changed) control.changed()
        } catch (e) { console.warn("limit.py returned no result") }
      }
    }
    onExited: {
      if (!pending) return
      pending = false
      Qt.callLater(control.evaluate)
    }
  }
}
