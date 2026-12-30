import QtQuick

// Same interface the panel uses from Omarchy's KeyboardPanel, without a window.
Item {
  id: root
  property var anchorItem
  property var bar
  property var owner
  property bool open: false
  property Item focusTarget: null
  property int contentWidth: 100
  property int contentHeight: 100
  property Component content: null
  readonly property Item loadedContent: loader.item
  readonly property real loadedContentHeight: loader.item ? loader.item.implicitHeight : 0
  function fittedContentWidth(width) { return width }
  function fittedContentHeight(height) { return Math.min(height, 700) }
  width: contentWidth
  height: contentHeight
  Loader { id: loader; anchors.fill: parent; active: root.open; sourceComponent: root.content }
}
