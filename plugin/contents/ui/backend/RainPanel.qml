import QtQuick

Item {
    id: root
    property var options: ({})
    property bool paused: false
    property date now: new Date()
    readonly property int unit: Math.max(12, Math.round(Math.min(width / 110, height / 63)))
    Timer {
        interval: 1000
        running: !root.paused && clock.visible
        triggeredOnStart: true
        repeat: true
        onTriggered: root.now = new Date()
    }
    Column {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.rightMargin: Math.round(root.width * 0.024)
        anchors.bottomMargin: Math.max(54, Math.round(root.height * 0.062))
        spacing: 5
        width: Math.min(root.width - 12, root.unit * 18)
        Loader {
            width: parent.width
            active: root.options.media !== false
            source: "Playing.qml"
            onLoaded: item.unit = Qt.binding(() => root.unit)
        }
        Rectangle {
            id: clock
            visible: root.options.clock !== false || root.options.date !== false
            color: "#cc0c0d12"
            radius: 5
            width: parent.width
            height: root.unit * 2.35
            Text {
                anchors.centerIn: parent
                color: "#fff5dd"
                font.family: "monospace"
                font.pixelSize: root.unit
                text: [root.options.date !== false ? Qt.formatDate(root.now, "ddd  dd.MM.yyyy") : "",
                       root.options.clock !== false ? Qt.formatTime(root.now, "HH:mm") : ""].filter(Boolean).join("   ")
            }
        }
    }
}
