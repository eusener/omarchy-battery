import QtQuick
import qs.Commons

Item {
  id: line
  property string label: ""
  property string value: ""
  property bool dimmed: false
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  width: parent ? parent.width : 0
  implicitHeight: Math.max(lineLabel.implicitHeight, lineValue.implicitHeight)

  Text {
    id: lineLabel
    width: parent.width * 0.45
    text: line.label
    textFormat: Text.PlainText
    wrapMode: Text.Wrap
    color: line.foreground
    opacity: 0.6
    font.family: line.fontFamily
    font.pixelSize: Style.font.bodySmall
  }
  Text {
    id: lineValue
    anchors.right: parent.right
    width: parent.width * 0.52
    horizontalAlignment: Text.AlignRight
    text: line.value
    textFormat: Text.PlainText
    wrapMode: Text.WrapAtWordBoundaryOrAnywhere
    color: line.foreground
    opacity: line.dimmed ? 0.4 : 1
    font.family: line.fontFamily
    font.pixelSize: Style.font.bodySmall
  }
}
