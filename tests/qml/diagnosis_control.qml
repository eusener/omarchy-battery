import QtQuick
import Quickshell
import Quickshell.Io

// Drives DiagnosisControl against fake agent, clipboard and default-agent commands.
ShellRoot {
  id: root
  property var item
  property int step: 0
  property string shown: ""
  function check(ok, what) { console.log((ok ? "TEST_OK " : "TEST_FAIL ") + what) }
  Item { id: host }
  Process { id: setAgent }
  function agent(name) { setAgent.command = ["sh", "-c", "printf %s \"$1\" > \"$FAKE_AGENT\"", "sh", name]; setAgent.running = true }
  Timer {
    interval: 1500; repeat: true; running: true
    onTriggered: {
      switch (root.step++) {
      case 0:
        var component = Qt.createComponent("file://@PROJECT@/DiagnosisControl.qml")
        if (component.status !== Component.Ready) { root.check(false, component.errorString()); Qt.quit(); return }
        root.item = component.createObject(host, { language: "pt-BR" })
        root.item.activate("send")
        root.item.activate("diagnose")
        break
      case 1:
      case 2:
        if (root.item.phase === "collecting") { root.step--; return }
        root.step = 3
        root.check(root.item.phase === "preview" && root.item.agentName === "Claude", "preview names the agent")
        root.item.activate("copy")
        root.item.activate("dismiss")
        root.check(root.item.text === "", "closing forgets the report")
        root.item.activate("send")
        root.item.activate("diagnose")
        break
      case 3:
        if (root.item.phase === "collecting") { root.step--; return }
        root.shown = root.item.text
        root.agent("codex")
        break
      case 4:
        root.item.activate("send")
        break
      case 5:
        root.check(root.item.phase === "changed" && root.item.agentName === "Codex", "a changed agent asks again")
        root.check(root.item.text === root.shown, "the report stays the same")
        root.item.activate("send")
        break
      case 6:
        root.check(root.item.phase === "sent", "confirmed report is sent")
        root.item.activate("send")
        console.log("TEST_TEXT " + Qt.btoa(root.shown))
        root.agent("")
        break
      case 7:
        root.item.activate("diagnose")
        break
      case 8:
        if (root.item.phase === "collecting") { root.step--; return }
        root.check(root.item.previewing && root.item.agentName === "", "without an agent the report is still shown")
        root.item.activate("send")
        break
      case 9:
        Qt.quit()
      }
    }
  }
}
