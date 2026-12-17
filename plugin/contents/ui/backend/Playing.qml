import QtQuick
import org.kde.plasma.private.mpris as Mpris

Rectangle {
    id: card
    property int unit: 16
    Mpris.Mpris2Model { id: players }
    readonly property var player: players.currentPlayer
    visible: !!player && player.playbackStatus === Mpris.PlaybackStatus.Playing && !!player.track
    implicitHeight: visible ? 4 * unit : 0
    radius: 5
    color: "#cc0c0d12"
    Column {
        anchors.centerIn: parent
        width: parent.width - 2 * card.unit
        Repeater {
            model: card.visible ? [card.player.track, card.player.artist] : []
            Text {
                width: parent.width
                text: modelData || ""
                textFormat: Text.PlainText
                elide: Text.ElideRight
                font.pixelSize: index ? card.unit * 0.8 : card.unit
                color: index ? "#a4dbad" : "#fff5dd"
            }
        }
    }
}
