import QtQuick
import Quickshell
import Quickshell.Io

// Collects the report, then sends exactly the previewed text to the agent the
// user saw. Each report needs its own confirmation.
Item {
  id: control
  property string language: "en"
  property string limitMode: "manual"
  property string text: ""
  property string agent: ""
  property string agentName: agent === "" ? "" : agent.charAt(0).toUpperCase() + agent.slice(1)
  // "", collecting, preview, changed, copied, sent or error
  property string phase: ""
  readonly property bool previewing: phase === "preview" || phase === "changed" || phase === "copied"
  property bool sending: false
  visible: false

  function activate(row) {
    if (row === "diagnose") start()
    else if (row === "send") send()
    else if (row === "copy") copy()
    else if (row === "dismiss") dismiss()
  }

  function start() {
    if (reportProc.running) return
    text = ""
    phase = "collecting"
    reportProc.command = ["python3", Qt.resolvedUrl("diagnose.py").toString().replace(/^file:\/\//, ""),
      "--language", language, "--mode", limitMode]
    reportProc.running = true
  }

  function send() {
    if (!previewing || agent === "" || agentProc.running) return
    sending = true
    agentProc.running = true
  }

  function copy() {
    if (!previewing) return
    Quickshell.execDetached(["wl-copy", "--", text])
    phase = "copied"
  }

  function dismiss() {
    text = ""
    phase = ""
    sending = false
  }

  Process {
    id: reportProc
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        try { control.text = JSON.parse(text).text || "" } catch (e) { control.text = "" }
        if (control.phase !== "collecting") return
        if (control.text === "") control.phase = "error"
        else agentProc.running = true
      }
    }
  }

  // Read before the preview and again before sending.
  Process {
    id: agentProc
    command: ["omarchy-default-agent"]
    stdout: StdioCollector {
      waitForEnd: true
      onStreamFinished: {
        var found = text.trim()
        if (!/^[a-z0-9-]{1,32}$/.test(found)) found = ""
        var same = found === control.agent
        control.agent = found
        if (control.phase === "collecting") control.phase = "preview"
        else if (control.sending && control.previewing) {
          if (!same) control.phase = "changed"
          else {
            Quickshell.execDetached(["omarchy-agent", "--agent", found, "--prompt", control.text])
            control.phase = "sent"
          }
        }
        control.sending = false
      }
    }
  }
}
