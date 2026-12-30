import QtQuick
import Quickshell.Io

// Follows calibrate.py. Actions wait on a password dialog, so they run apart
// from the periodic status reading.
Item {
  id: control
  property bool released: false
  property var status: ({})
  property bool confirming: false
  readonly property bool running: status.phase === "discharging" || status.phase === "charging"
  readonly property bool busy: actionProc.running
  signal changed()
  visible: false

  function command(action) {
    return ["python3", Qt.resolvedUrl("calibrate.py").toString().replace(/^file:\/\//, ""), action]
  }

  function refresh() {
    if (released && !statusProc.running && !actionProc.running) statusProc.running = true
  }

  function activate(row) {
    if (!released || busy) return
    if (row === "calibrate") confirming = true
    else if (row === "calibrateBack") confirming = false
    else if (row === "calibrateConfirm" && confirming) { confirming = false; act("start") }
    else if (row === "calibrateCancel") act("cancel")
    else if (row === "calibrateRecover") act("recover")
  }

  function act(action) {
    actionProc.command = command(action)
    actionProc.running = true
  }

  function read(text) {
    try { control.status = JSON.parse(text) } catch (e) { console.warn("calibrate.py returned no result") }
  }

  Process {
    id: statusProc
    command: control.command("status")
    // A reading that started before an action must not hide its outcome.
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: if (!actionProc.running) control.read(text) }
  }
  Process {
    id: actionProc
    stdout: StdioCollector { waitForEnd: true; onStreamFinished: control.read(text) }
    onExited: control.changed()
  }
}
