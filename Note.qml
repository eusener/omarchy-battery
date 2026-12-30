import QtQuick
import qs.Commons

// Wrapping secondary text. Always plain: some of it comes from commands.
Text {
  property color foreground: "white"
  property string fontFamily: "sans-serif"
  width: parent ? parent.width : 0
  visible: text !== ""
  textFormat: Text.PlainText
  wrapMode: Text.Wrap
  color: foreground
  opacity: 0.65
  font.family: fontFamily
  font.pixelSize: Style.font.caption
}
