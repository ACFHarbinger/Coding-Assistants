import QtQuick
import QtQuick3D
import QtQuick3D.AssetUtils
import RoguePlay.AtlasBuildings3D 1.0

Item {
    id: root
    anchors.fill: parent

    // Adaptive nocturnal / candlelit / clay studio backdrop matching the active lighting preset.
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: buildingController.lightingPreset === 1 ? "#241711" :
                       (buildingController.lightingPreset === 2 ? "#2b2928" : "#151929")
            }
            GradientStop {
                position: 0.65
                color: buildingController.lightingPreset === 1 ? "#170f0b" :
                       (buildingController.lightingPreset === 2 ? "#1e1d1c" : "#0e101a")
            }
            GradientStop {
                position: 1.0
                color: "#090808"
            }
        }
    }

    View3D {
        id: view3d
        anchors.fill: parent
        camera: mainCamera
        visible: buildingController.hasModel && buildingController.modelError === ""

        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
            debugSettings: DebugSettings {
                wireframeEnabled: buildingController.wireframeEnabled
                materialOverride: buildingController.wireframeEnabled ? DebugSettings.Normals :
                                  (buildingController.clayOverride ? DebugSettings.Diffuse : DebugSettings.None)
            }
        }

        PerspectiveCamera {
            id: mainCamera
            position: buildingController.camPos
            eulerRotation: Qt.vector3d(-buildingController.camPitchDeg, buildingController.camYawDeg, 0)
            clipNear: buildingController.clipNear
            clipFar: buildingController.clipFar
            fieldOfView: 42.0
        }

        // Key light: nocturnal moonlight (0), warm salon candle (1), neutral studio (2).
        DirectionalLight {
            eulerRotation: Qt.vector3d(-42, -32, 0)
            brightness: buildingController.lightingPreset === 1 ? 1.55 :
                        (buildingController.lightingPreset === 2 ? 1.35 : 1.30)
            color: buildingController.lightingPreset === 1 ? "#ffe0a8" :
                   (buildingController.lightingPreset === 2 ? "#ffffff" : "#b8d4ff")
            ambientColor: buildingController.lightingPreset === 1 ? "#3a2518" :
                          (buildingController.lightingPreset === 2 ? "#4a4846" : "#1d2236")
        }

        // Fill / bounce light (warm lantern glow in Moonlit mode!).
        DirectionalLight {
            eulerRotation: Qt.vector3d(-18, 138, 0)
            brightness: buildingController.lightingPreset === 1 ? 0.72 :
                        (buildingController.lightingPreset === 2 ? 0.65 : 0.78)
            color: buildingController.lightingPreset === 1 ? "#d9824f" :
                   (buildingController.lightingPreset === 2 ? "#d6dce6" : "#ffbe6b")
        }

        // Subtle rim light for architectural silhouette separation.
        DirectionalLight {
            eulerRotation: Qt.vector3d(24, 195, 0)
            brightness: 0.42
            color: buildingController.lightingPreset === 2 ? "#e8e8e8" : "#9db8e0"
        }

        // Warm-gold turntable plinth aligned under the loaded glTF model's bounds.
        Model {
            geometry: TurntablePlinthGeometry {
                radius: buildingController.plinthRadius
                plinthY: buildingController.plinthY
            }
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: buildingController.lightingPreset === 2 ? "#b5afa8" : "#d9a74a"
                opacity: 0.42
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }

        // Local glTF / GLB runtime loader (QtQuick3D.AssetUtils).
        RuntimeLoader {
            id: modelLoader
            source: buildingController.modelSourceUrl

            function syncBounds() {
                if (status === RuntimeLoader.Success) {
                    buildingController.onModelReady(bounds.minimum, bounds.maximum)
                } else if (status === RuntimeLoader.Error) {
                    buildingController.onModelError(errorString)
                }
            }

            onStatusChanged: syncBounds()
            onBoundsChanged: {
                if (status === RuntimeLoader.Success) {
                    buildingController.onModelReady(bounds.minimum, bounds.maximum)
                }
            }
        }
    }

    // Turntable Orbit / Pan / Zoom interaction area.
    MouseArea {
        anchors.fill: parent
        enabled: view3d.visible
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton

        property real lastX: 0
        property real lastY: 0
        property bool panning: false

        onPressed: function(mouse) {
            lastX = mouse.x
            lastY = mouse.y
            panning = (mouse.button === Qt.RightButton) ||
                      (mouse.button === Qt.MiddleButton) ||
                      ((mouse.modifiers & Qt.ShiftModifier) !== 0)
        }

        onPositionChanged: function(mouse) {
            if (!pressed) return
            var dx = mouse.x - lastX
            var dy = mouse.y - lastY
            lastX = mouse.x
            lastY = mouse.y
            if (panning) {
                buildingController.panBy(dx, dy, height)
            } else {
                buildingController.orbitBy(-dx * 0.42, dy * 0.34)
            }
        }

        onDoubleClicked: function(mouse) {
            if (mouse.button === Qt.LeftButton) {
                buildingController.resetCamera()
            }
        }

        onWheel: function(wheel) {
            var delta = wheel.angleDelta.y
            if (delta !== 0) {
                buildingController.zoomBy(delta > 0 ? 0.88 : 1.136)
            }
        }
    }

    // Empty / Pending Model Placeholder (dashed isometric wireframe cube matching mockup 05).
    Item {
        id: emptyState
        anchors.fill: parent
        visible: !view3d.visible

        Rectangle {
            anchors.centerIn: parent
            width: Math.min(parent.width - 48, 520)
            height: 286
            radius: 12
            color: "#c818120e"
            border.color: "#5b4230"
            border.width: 1

            Column {
                anchors.centerIn: parent
                width: parent.width - 48
                spacing: 12

                // Crisp vector dashed isometric wireframe cube.
                Canvas {
                    width: 112
                    height: 112
                    anchors.horizontalCenter: parent.horizontalCenter
                    onPaint: {
                        var ctx = getContext("2d")
                        ctx.clearRect(0, 0, width, height)
                        ctx.strokeStyle = "#d9a74a"
                        ctx.lineWidth = 1.6
                        ctx.setLineDash([5, 4])

                        var cx = width * 0.5
                        var cy = height * 0.5
                        var r = 40
                        var dx = r * 0.866
                        var dy = r * 0.5

                        var top = [cx, cy - r]
                        var tr  = [cx + dx, cy - dy]
                        var br  = [cx + dx, cy + dy]
                        var bot = [cx, cy + r]
                        var bl  = [cx - dx, cy + dy]
                        var tl  = [cx - dx, cy - dy]
                        var ctr = [cx, cy]

                        function line(a, b) {
                            ctx.beginPath()
                            ctx.moveTo(a[0], a[1])
                            ctx.lineTo(b[0], b[1])
                            ctx.stroke()
                        }

                        // Outer hexagon
                        line(top, tr); line(tr, br); line(br, bot)
                        line(bot, bl); line(bl, tl); line(tl, top)
                        // Visible front edges
                        line(tl, ctr); line(tr, ctr); line(bot, ctr)
                        // Faint inner back edges
                        ctx.strokeStyle = "#6e5540"
                        ctx.setLineDash([3, 4])
                        line(top, ctr); line(bl, ctr); line(br, ctr)
                    }
                }

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: buildingController.placeholderHeadline
                    color: "#f6e7d4"
                    font.pixelSize: 15
                    font.bold: true
                    wrapMode: Text.WordWrap
                }

                Rectangle {
                    anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(parent.width, pathText.implicitWidth + 24)
                    height: pathText.implicitHeight + 10
                    radius: 6
                    color: "#221812"
                    border.color: "#4a3527"

                    Text {
                        id: pathText
                        anchors.centerIn: parent
                        width: Math.min(implicitWidth, parent.parent.width - 24)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideMiddle
                        text: buildingController.placeholderHint
                        color: "#f6d37b"
                        font.pixelSize: 11
                        font.family: "monospace"
                    }
                }

                Text {
                    width: parent.width
                    horizontalAlignment: Text.AlignHCenter
                    text: buildingController.placeholderStatus
                    color: "#bfa992"
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }
        }
    }
}
