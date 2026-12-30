import QtQuick
import qs.Commons

Rectangle {
  id: metric
  property string label: ""
  property string value: ""
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  implicitHeight: content.implicitHeight + Style.space(24)
  radius: Style.cornerRadius
  color: Qt.rgba(foreground.r, foreground.g, foreground.b, 0.045)

  Column {
    id: content
    anchors.left: parent.left
    anchors.right: parent.right
    anchors.top: parent.top
    anchors.margins: Style.space(12)
    spacing: Style.space(6)
    Text {
      width: parent.width
      text: metric.label
      textFormat: Text.PlainText
      wrapMode: Text.Wrap
      color: metric.foreground
      opacity: 0.6
      font.family: metric.fontFamily
      font.pixelSize: Style.font.caption
    }
    Text {
      width: parent.width
      text: metric.value
      textFormat: Text.PlainText
      wrapMode: Text.Wrap
      color: metric.foreground
      font.family: metric.fontFamily
      font.pixelSize: Style.font.title
      font.bold: true
    }
  }
}
