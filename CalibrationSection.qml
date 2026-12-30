import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "UsageModel.js" as UsageModel

Column {
  id: section
  property var status: ({})
  property bool confirming: false
  property bool busy: false
  property string cursorRow: ""
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  readonly property bool running: status.phase === "discharging" || status.phase === "charging"
  readonly property var last: status.last || null
  readonly property var rows: {
    if (status.stuck === true) return ["calibrateRecover"]
    if (running) return ["calibrateCancel"]
    if (status.missing) return []
    return confirming ? ["calibrateConfirm", "calibrateBack"] : ["calibrate"]
  }
  signal activated(string row)
  signal rowHovered(string row)
  spacing: Style.space(10)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function rowItem(row) {
    for (var i = 0; i < buttons.count; i++) {
      if (buttons.itemAt(i) && buttons.itemAt(i).modelData === row) return buttons.itemAt(i)
    }
    return section
  }
  function capacity(value) {
    return typeof value === "number" ? Commons.I18n.formatNumber(value, last.unit === "Wh" ? 2 : 0) + " " + last.unit : "—"
  }

  readonly property string statusText: {
    if (status.stuck === true) return strings.t("calibrationStuck")
    if (running) return strings.t(status.phase === "discharging" ? "calibrationDischarging" : "calibrationCharging")
    if (status.missing === "tlp") return strings.t("calibrationNeedsTlp")
    if (confirming) return strings.t("calibrationConfirm")
    return strings.t("calibrationIntro")
  }
  readonly property string lastText: {
    if (!last || running) return ""
    var date = new Date(last.at * 1000).toLocaleDateString(Qt.locale(Commons.I18n.formatLocale), Locale.ShortFormat)
    if (last.phase === "done") return strings.t("calibrationDone").arg(date).arg(capacity(last.full_before)).arg(capacity(last.full_after))
    if (last.phase === "cancelled") return strings.t("calibrationCancelled").arg(date)
    var known = { unplugged: 1, interrupted: 1, timeout: 1, failed: 1 }
    return strings.t("calibrationIncomplete").arg(date) + (known[last.reason] ? " " + strings.t("calibrationReason_" + last.reason) : "")
  }
  readonly property string errorText: {
    var known = { unplugged: 1, refused: 1, restore: 1, storage: 1, running: 1, missing: 1 }
    return known[status.error] ? strings.t("calibrationError_" + status.error) : ""
  }

  PanelSectionHeader {
    text: strings.t("calibrationTitle")
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  Note {
    text: section.statusText
    foreground: section.status.stuck === true ? Commons.Color.urgent : section.foreground
    fontFamily: section.fontFamily
  }
  Row {
    visible: section.running
    width: parent.width
    spacing: Style.space(8)
    Metric {
      width: (parent.width - parent.spacing) / 2
      label: strings.t("calibrationCharge")
      value: typeof section.status.percentage === "number" ? Commons.I18n.formatNumber(section.status.percentage, 0) + "%" : "—"
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
    Metric {
      width: (parent.width - parent.spacing) / 2
      label: strings.t(section.status.phase === "charging" ? "calibrationUntilFull" : "calibrationUntilEmpty")
      value: typeof section.status.eta === "number" ? UsageModel.duration(section.status.eta, strings.t, Commons.I18n.formatNumber) : "—"
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
  }
  Repeater {
    id: buttons
    model: section.rows
    Button {
      required property string modelData
      width: section.width
      text: strings.t(modelData)
      enabled: !section.busy
      opacity: enabled ? 1 : 0.5
      foreground: section.foreground
      fontFamily: section.fontFamily
      fontSize: Style.font.bodySmall
      bordered: true
      hasCursor: section.cursorRow === modelData
      onClicked: section.activated(modelData)
      onHovered: function(inside) { if (inside) section.rowHovered(modelData) }
    }
  }
  Note {
    text: section.lastText
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  Note {
    text: section.errorText
    foreground: Commons.Color.urgent
    fontFamily: section.fontFamily
    opacity: 1
  }
}
