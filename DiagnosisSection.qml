import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Report preview and the choice to send it. Shows the text as it will be sent.
Column {
  id: section
  property string phase: ""
  property string report: ""
  property string agentName: ""
  property string cursorRow: ""
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  readonly property bool previewing: phase === "preview" || phase === "changed" || phase === "copied"
  readonly property var rows: previewing ? (agentName !== "" ? ["send", "copy", "dismiss"] : ["copy", "dismiss"]) : ["diagnose"]
  signal activated(string row)
  signal rowHovered(string row)
  spacing: Style.space(10)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function rowItem(row) {
    return row === "send" ? sendButton : (row === "copy" ? copyButton : (row === "dismiss" ? dismissButton : startButton))
  }

  readonly property string statusText: {
    if (phase === "collecting") return strings.t("diagnosisCollecting")
    if (phase === "error") return strings.t("diagnosisError")
    if (phase === "sent") return strings.t("diagnosisSent").arg(agentName)
    if (phase === "copied") return strings.t("diagnosisCopied")
    if (previewing && agentName === "") return strings.t("diagnosisNoAgent")
    if (phase === "changed") return strings.t("diagnosisChanged").arg(agentName)
    if (phase === "preview") return strings.t("diagnosisReady").arg(agentName)
    return strings.t("diagnosisIntro")
  }

  component Action: Button {
    property string row: ""
    width: section.width
    foreground: section.foreground
    fontFamily: section.fontFamily
    fontSize: Style.font.bodySmall
    bordered: true
    hasCursor: section.cursorRow === row
    onClicked: section.activated(row)
    onHovered: function(inside) { if (inside) section.rowHovered(row) }
  }

  PanelSectionHeader {
    text: strings.t("diagnosisTitle")
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  Note {
    text: section.statusText
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  Action {
    id: startButton
    row: "diagnose"
    visible: !section.previewing
    enabled: section.phase !== "collecting"
    opacity: enabled ? 1 : 0.5
    text: strings.t("diagnosisStart")
  }
  Action {
    id: sendButton
    row: "send"
    visible: section.previewing && section.agentName !== ""
    text: strings.t("diagnosisSend").arg(section.agentName)
  }
  Row {
    visible: section.previewing
    width: parent.width
    spacing: Style.space(8)
    Action {
      id: copyButton
      row: "copy"
      width: (section.width - parent.spacing) / 2
      text: strings.t("diagnosisCopy")
    }
    Action {
      id: dismissButton
      row: "dismiss"
      width: copyButton.width
      text: strings.t("diagnosisClose")
    }
  }
  Rectangle {
    visible: section.previewing
    width: parent.width
    height: body.implicitHeight + Style.space(24)
    radius: Style.cornerRadius
    color: Qt.rgba(section.foreground.r, section.foreground.g, section.foreground.b, 0.045)
    Note {
      id: body
      x: Style.space(12)
      y: Style.space(12)
      width: parent.width - Style.space(24)
      text: section.report
      opacity: 0.85
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
  }
}
