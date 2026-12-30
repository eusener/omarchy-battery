import QtQuick
import qs.Commons
import qs.Commons as Commons
import qs.Ui
import "UsageModel.js" as UsageModel

// Measured use of one battery: how long, how fast, and the discharge chart.
Column {
  id: section
  property var session: null
  property bool loaded: false
  property bool failed: false
  property bool storageFailed: false
  property bool hasPercentage: true
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  readonly property var average: UsageModel.average(session)
  readonly property var rate: UsageModel.rate(session)
  readonly property var asleep: UsageModel.suspendTotals(session)
  spacing: Style.space(12)

  Commons.Translations { id: strings; directory: Qt.resolvedUrl("i18n") }

  function duration(seconds) {
    return UsageModel.duration(seconds, strings.t, Commons.I18n.formatNumber)
  }
  function percent(value) { return Commons.I18n.formatNumber(value, 0) }

  readonly property string statusText: {
    if (failed) return strings.t("usageError")
    if (storageFailed) return strings.t("usageStorageError")
    if (!loaded) return strings.t("usageLoading")
    if (!session) return strings.t(hasPercentage ? "usageEmpty" : "usageNoPercentage")
    return strings.t(session.active ? "usageActive" : "usageCompleted")
  }

  PanelSectionHeader {
    text: strings.t("usageTitle")
    foreground: section.foreground
    fontFamily: section.fontFamily
  }
  Note {
    text: section.statusText
    foreground: section.foreground
    fontFamily: section.fontFamily
    font.pixelSize: Style.font.bodySmall
  }

  Column {
    visible: section.session !== null
    width: parent.width
    spacing: Style.space(12)

    Row {
      id: metrics
      width: parent.width
      spacing: Style.space(8)
      readonly property real cardHeight: Math.max(measured.implicitHeight, pace.implicitHeight, mean.implicitHeight)
      Metric {
        id: measured
        width: (metrics.width - metrics.spacing * 2) / 3
        height: metrics.cardHeight
        label: strings.t("usageMeasured")
        value: section.session ? section.duration(section.session.elapsed) : "—"
        foreground: section.foreground
        fontFamily: section.fontFamily
      }
      Metric {
        id: pace
        width: measured.width
        height: metrics.cardHeight
        label: strings.t("usageRate")
        value: section.rate !== null ? strings.t("usageRateValue").arg(Commons.I18n.formatNumber(section.rate, 1)) : "—"
        foreground: section.foreground
        fontFamily: section.fontFamily
      }
      Metric {
        id: mean
        width: measured.width
        height: metrics.cardHeight
        label: strings.t("usageAverage")
        value: section.average.count > 0 ? section.duration(section.average.seconds) : "—"
        foreground: section.foreground
        fontFamily: section.fontFamily
      }
    }
    Note {
      text: section.average.count === 1 ? strings.t("usageAverageOne")
        : (section.average.count > 1 ? strings.t("usageAverageMany").arg(section.percent(section.average.count))
        : strings.t("usageAverageEmpty"))
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
    Note {
      text: section.session && section.rate === null ? strings.t("usageRateEmpty") : ""
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
    Detail {
      label: strings.t("usageCharge")
      value: section.session ? strings.t("usageChargeRange").arg(section.percent(section.session.start_percentage)).arg(section.percent(section.session.end_percentage)) : "—"
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
    Note {
      text: strings.t("usageAxes")
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
    UsageChart {
      width: parent.width
      height: implicitHeight
      session: section.session
      foreground: section.foreground
      fontFamily: section.fontFamily
      accessibleLabel: strings.t("usageAxes")
    }
    Row {
      visible: section.asleep.count > 0
      width: parent.width
      spacing: Style.space(8)
      Rectangle {
        id: legend
        width: Style.space(2)
        height: Style.space(12)
        color: Commons.Color.accent
      }
      Note {
        width: parent.width - legend.width - parent.spacing
        text: strings.t("usageAsleep").arg(section.duration(section.asleep.seconds)).arg(section.percent(section.asleep.drop))
        foreground: section.foreground
        fontFamily: section.fontFamily
      }
    }
    Note {
      text: strings.t(section.session && section.session.partial ? "usagePartial" : "usageNote")
      foreground: section.foreground
      fontFamily: section.fontFamily
    }
  }
}
