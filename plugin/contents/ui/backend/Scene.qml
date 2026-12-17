import QtQuick 2.5
import com.github.catsout.wallpaperEngineKde 1.2
import ".."

Item{
    id: sceneItem
    anchors.fill: parent
    property alias source: player.source
    property string assets: "assets"
    property int displayMode: background.displayMode
    readonly property string projectId: String(source).split("/").slice(-2)[0] || ""
    readonly property bool rainWall: projectId === "3623432618"
    readonly property var layers: {
        try { return JSON.parse(background.layerSettings || "{}")[projectId] || {} }
        catch (_) { return {} }
    }
    readonly property string userPropsJson: {
        let props = JSON.parse(background.userPropsJson || "{}")
        let hidden = Array.isArray(layers.hidden) ? layers.hidden.slice() : []
        // The original groups depend on unsupported SceneScript media callbacks.
        if (rainWall && layers.native !== false) hidden.push(434, 446)
        if (hidden.length) props.__kdeHiddenLayers = hidden
        return JSON.stringify(props)
    }
    property bool paused: false
    property var volumeFade: Common.createVolumeFade(
        sceneItem, 
        Qt.binding(function() { return background.mute ? 0 : background.volume; }),
        (volume) => { player.volume = volume / 100.0; }
    )

    onDisplayModeChanged: {
        if(displayMode == Common.DisplayMode.Scale)
            player.fillMode = SceneViewer.STRETCH;
        else if(displayMode == Common.DisplayMode.Aspect)
            player.fillMode = SceneViewer.ASPECTFIT;
        else if(displayMode == Common.DisplayMode.Crop)
            player.fillMode = SceneViewer.ASPECTCROP;
    }

    // Force fillMode update on background.displayMode change
    Timer {
        id: displayModeFixTimer
        interval: 50
        repeat: false
        onTriggered: sceneItem.displayModeChanged()
    }
    Connections {
        target: background
        function onDisplayModeChanged() {
            displayModeFixTimer.restart();
        }
    }

    Timer {
        id: resizeTimer
        interval: 100
        onTriggered: {
            if (player.needsResize()) background.recreateScene(sceneItem);
        }
    }

    SceneViewer {
        id: player
        anchors.fill: parent
        fps: background.fps
        muted: background.mute
        cachePasses: background.cacheScenePasses
        shareGpu: background.shareGpuContext
        mirrorScene: background.mirrorScene
        speed: background.speed
        assets: sceneItem.assets
        userProperties: sceneItem.userPropsJson
        onWidthChanged: resizeTimer.restart()
        onHeightChanged: resizeTimer.restart()
        onRenderScaleChanged: resizeTimer.restart()
        Component.onCompleted: {
            player.setAcceptMouse(true);
            player.setAcceptHover(true);
        }

        Connections {
            target: player
            function onFirstFrame() {
                background.sig_backendFirstFrame('scene');
            }
        }
    }

    Component.onCompleted: {
        background.nowBackend = 'scene';
        sceneItem.displayModeChanged();
    }
    Loader {
        anchors.fill: parent
        active: sceneItem.rainWall && sceneItem.layers.native !== false
        source: "RainPanel.qml"
        onLoaded: {
            item.options = Qt.binding(() => sceneItem.layers)
            item.paused = Qt.binding(() => sceneItem.paused)
        }
    }

    function play() {
        paused = false
        volumeFade.start();
        player.play();
    }
    function pause() {
        paused = true
        volumeFade.stop();
        player.pause();
    }
    
    function getMouseTarget() {
        return Qt.binding(function() { return player; })
    }

    function resetPointer() {
        player.centerPointer()
    }
}
