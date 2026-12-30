import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui

// Charge limit controls. The state shown is the one read from the hardware.
Column {
  id: section
  property string limitState: "off"
  property string end: ""
  property bool automatic: false
  property var decision: null
  property bool failed: false
  property bool busy: false
  property real percentage: 0
  property string cursorRow: ""
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  readonly property bool on: limitState === "on" || limitState === "once"
  readonly property var rows: on ? ["limit", "once", "auto"] : ["limit", "auto"]
  signal activated(string row)
  signal rowHovered(string row)
  spacing: Style.space(10)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function rowItem(row) { return row === "limit" ? limitRow : (row === "once" ? onceRow : autoRow) }

  readonly property string reasonText: {
    if (!automatic) return ""
    if (!decision) return strings.t("limitReasonWaiting")
    var known = { long: 1, heavy: 1, light: 1, little: 1, once: 1, calibrating: 1 }
    return known[decision.reason] ? strings.t("limitReason_" + decision.reason) : ""
  }

  component SwitchRow: Toggle {
    property string row: ""
    width: section.width
    foreground: section.foreground
    fontFamily: section.fontFamily
    titleSize: Style.font.bodySmall
    activeFocusOnTab: false
    opacity: section.busy ? 0.6 : 1
    hasCursor: section.cursorRow === row
    onClicked: if (!section.busy) section.activated(row)
    onHovered: function(inside) { if (inside) section.rowHovered(row) }
  }

  PanelSectionHeader {
    text: strings.t("limitTitle")
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  SwitchRow {
    id: limitRow
    row: "limit"
    label: section.end !== "" ? strings.t("limitTo").arg(section.end) : strings.t("limitToggle")
    description: section.limitState === "once" ? strings.t("limitPaused")
      : (section.on && section.percentage > Number(section.end) ? strings.t("limitNextCharge") : "")
    checked: section.limitState === "on"
  }
  SwitchRow {
    id: onceRow
    row: "once"
    visible: section.on
    label: strings.t("limitOnce")
    description: strings.t("limitOnceNote")
    checked: section.limitState === "once"
  }
  SwitchRow {
    id: autoRow
    row: "auto"
    label: strings.t("limitAuto")
    description: strings.t("limitAutoNote")
    checked: section.automatic
  }
  Note {
    text: section.reasonText
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  Note {
    text: section.failed || (section.automatic && section.decision && section.decision.failed === true) ? strings.t("limitFailed") : ""
    foreground: Commons.Color.urgent
    fontFamily: section.fontFamily
    opacity: 1
  }
}
