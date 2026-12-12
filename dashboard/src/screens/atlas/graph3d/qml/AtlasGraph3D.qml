import QtQuick
import QtQuick3D
import RoguePlay.AtlasGraph3D 1.0

Item {
    id: root
    anchors.fill: parent

    // Deep warm-obsidian backdrop matching the Lore Atlas visual palette.
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#1a1310" }
            GradientStop { position: 0.55; color: "#120d0b" }
            GradientStop { position: 1.0; color: "#0b0807" }
        }
    }

    View3D {
        id: view3d
        anchors.fill: parent
        camera: mainCamera

        environment: SceneEnvironment {
            backgroundMode: SceneEnvironment.Transparent
            antialiasingMode: SceneEnvironment.MSAA
            antialiasingQuality: SceneEnvironment.High
        }

        PerspectiveCamera {
            id: mainCamera
            position: graph3dController.camPos
            eulerRotation: Qt.vector3d(-graph3dController.camPitchDeg, graph3dController.camYawDeg, 0)
            clipNear: 12.0
            clipFar: 4200.0
            fieldOfView: 44.0
        }

        DirectionalLight {
            eulerRotation: Qt.vector3d(-38, -24, 0)
            brightness: 1.15
            color: "#fff2dc"
        }

        DirectionalLight {
            eulerRotation: Qt.vector3d(25, 145, 0)
            brightness: 0.45
            color: "#8eb8e5"
        }

        // Subtle concentric perspective floor rings & compass spokes for 3D depth cues.
        Model {
            geometry: FloorRingsGeometry {
                innerRadius: graph3dController.innerRingRadius
                midRadius: graph3dController.midRingRadius
                outerRadius: graph3dController.outerRingRadius
                floorY: graph3dController.floorY
            }
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#c89a4a"
                opacity: 0.24
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }

        // --- Background / Dimmed 3D Relationship Ribbons ---
        // Dimmed to 18% when a node is focused/hovered (U0 spec §4.2), 62% otherwise.
        Model {
            geometry: graph3dController.solidBgGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#e6d2b5"
                opacity: graph3dController.backgroundEdgeOpacity
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }
        Model {
            geometry: graph3dController.dashedBgGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#e38b3b"
                opacity: graph3dController.backgroundEdgeOpacity
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }
        Model {
            geometry: graph3dController.bidirBgGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#46c496"
                opacity: graph3dController.backgroundEdgeOpacity
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }
        Model {
            geometry: graph3dController.undirBgGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#b58cf2"
                opacity: graph3dController.backgroundEdgeOpacity
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }

        // --- Active / 1-Hop Highlighted 3D Relationship Ribbons (~94% opacity) ---
        Model {
            geometry: graph3dController.solidActiveGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#f7dfb6"
                opacity: 0.94
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }
        Model {
            geometry: graph3dController.dashedActiveGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#f7a54a"
                opacity: 0.94
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }
        Model {
            geometry: graph3dController.bidirActiveGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#5ee2b0"
                opacity: 0.95
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }
        Model {
            geometry: graph3dController.undirActiveGeometry
            materials: PrincipledMaterial {
                lighting: PrincipledMaterial.NoLighting
                baseColor: "#cba4ff"
                opacity: 0.94
                alphaMode: PrincipledMaterial.Blend
                cullMode: Material.NoCulling
            }
        }

        // --- Pickable Billboarded Circular Portrait Nodes ---
        Repeater3D {
            model: graph3dController.nodesModel
            delegate: Node {
                id: nodeAnchor
                required property var modelData
                position: Qt.vector3d(modelData.x, modelData.y, modelData.z)
                eulerRotation: Qt.vector3d(-graph3dController.camPitchDeg, graph3dController.camYawDeg, 0)

                property real pulseScale: 1.0
                SequentialAnimation on pulseScale {
                    running: modelData.selected && !graph3dController.reducedMotion
                    loops: Animation.Infinite
                    NumberAnimation { from: 1.0; to: 1.07; duration: 1200; easing.type: Easing.InOutSine }
                    NumberAnimation { from: 1.07; to: 1.0; duration: 1200; easing.type: Easing.InOutSine }
                }

                // Built-in #Rectangle is 100x100 in XY facing +Z.
                Model {
                    objectName: "node:" + nodeAnchor.modelData.id
                    source: "#Rectangle"
                    pickable: true
                    property real diameterScale: (nodeAnchor.modelData.radius * 2.0) / 100.0
                    property real s: diameterScale * (nodeAnchor.modelData.selected ? 1.12 * nodeAnchor.pulseScale : (nodeAnchor.modelData.hovered ? 1.06 : 1.0))
                    scale: Qt.vector3d(s, s, 1.0)
                    materials: PrincipledMaterial {
                        lighting: PrincipledMaterial.NoLighting
                        alphaMode: PrincipledMaterial.Blend
                        cullMode: Material.NoCulling
                        opacity: nodeAnchor.modelData.opacity
                        baseColorMap: Texture {
                            textureData: PortraitTextureData {
                                controller: graph3dController
                                nodeId: nodeAnchor.modelData.id
                                revision: nodeAnchor.modelData.textureRev
                            }
                            generateMipmaps: true
                            magFilter: Texture.Linear
                            minFilter: Texture.Linear
                            mipFilter: Texture.Linear
                        }
                    }
                }
            }
        }
    }

    // --- Interactive Camera + Pick Layer ---
    MouseArea {
        id: interactionArea
        anchors.fill: parent
        acceptedButtons: Qt.LeftButton | Qt.RightButton | Qt.MiddleButton
        hoverEnabled: true

        property real pressX: 0
        property real pressY: 0
        property real lastX: 0
        property real lastY: 0
        property bool dragged: false
        property bool panning: false
        property double lastHoverPickMs: 0

        onPressed: function(mouse) {
            pressX = mouse.x
            pressY = mouse.y
            lastX = mouse.x
            lastY = mouse.y
            dragged = false
            panning = (mouse.button === Qt.RightButton) ||
                      (mouse.button === Qt.MiddleButton) ||
                      ((mouse.modifiers & Qt.ShiftModifier) !== 0)
        }

        onPositionChanged: function(mouse) {
            if (pressed) {
                var dx = mouse.x - lastX
                var dy = mouse.y - lastY
                lastX = mouse.x
                lastY = mouse.y
                if (Math.hypot(mouse.x - pressX, mouse.y - pressY) > 4.0) {
                    dragged = true
                }
                if (panning) {
                    graph3dController.panBy(dx, dy, height)
                } else {
                    graph3dController.orbitBy(-dx * 0.36, dy * 0.30)
                }
            } else {
                var now = Date.now()
                if (now - lastHoverPickMs >= 36) {
                    lastHoverPickMs = now
                    var res = view3d.pick(mouse.x, mouse.y)
                    graph3dController.hoverFromPick(res.objectHit ? res.objectHit.objectName : "")
                }
            }
        }

        onReleased: function(mouse) {
            if (!dragged && mouse.button === Qt.LeftButton) {
                var res = view3d.pick(mouse.x, mouse.y)
                graph3dController.selectFromPick(res.objectHit ? res.objectHit.objectName : "")
            }
        }

        onDoubleClicked: function(mouse) {
            if (mouse.button === Qt.LeftButton) {
                var res = view3d.pick(mouse.x, mouse.y)
                if (res.objectHit) {
                    graph3dController.focusFromPick(res.objectHit.objectName)
                }
            }
        }

        onExited: {
            graph3dController.hoverFromPick("")
        }

        onWheel: function(wheel) {
            var delta = wheel.angleDelta.y
            if (delta !== 0) {
                var factor = delta > 0 ? 0.88 : 1.136
                graph3dController.zoomBy(factor)
            }
        }
    }

    // --- 2D Screen-Space Projected Labels (Crisp Native Qt HiDPI Typography) ---
    Item {
        id: labelOverlay
        anchors.fill: parent
        clip: true
        enabled: false
        visible: graph3dController.labelsVisible

        // 1-hop active edge pills projected at 3D quadratic Bézier midpoints.
        Repeater {
            model: graph3dController.activeEdgeLabelsModel
            delegate: Item {
                required property var modelData
                property int rev: graph3dController.cameraRev
                property vector3d proj: {
                    void(rev)
                    void(view3d.width)
                    void(view3d.height)
                    return view3d.mapFrom3DScene(Qt.vector3d(modelData.x, modelData.y, modelData.z))
                }
                visible: proj.z > 0.0 && proj.x > -80 && proj.x < root.width + 80 &&
                         proj.y > -40 && proj.y < root.height + 40
                x: Math.round(proj.x - pill.width * 0.5)
                y: Math.round(proj.y - pill.height * 0.5)

                Rectangle {
                    id: pill
                    width: Math.min(edgeText.implicitWidth, 195) + 14
                    height: edgeText.implicitHeight + 6
                    radius: 7
                    color: "#e21b130f"
                    border.width: 1
                    border.color: modelData.color

                    Text {
                        id: edgeText
                        anchors.centerIn: parent
                        text: modelData.text
                        color: "#f7ead7"
                        font.pixelSize: 11
                        font.weight: Font.DemiBold
                        width: Math.min(implicitWidth, 195)
                        elide: Text.ElideRight
                        maximumLineCount: 1
                    }
                }
            }
        }

        // Node nameplates projected cleanly underneath each 3D portrait medallion.
        Repeater {
            model: graph3dController.nodesModel
            delegate: Item {
                required property var modelData
                property int rev: graph3dController.cameraRev
                property vector3d proj: {
                    void(rev)
                    void(view3d.width)
                    void(view3d.height)
                    return view3d.mapFrom3DScene(
                        Qt.vector3d(modelData.x, modelData.y - modelData.radius - 7.0, modelData.z)
                    )
                }
                // Distance LOD: focused/neighbor nodes stay 100% legible; distant unfocused fade softly.
                property real distToCam: {
                    void(rev)
                    var cp = graph3dController.camPos
                    var dx = modelData.x - cp.x
                    var dy = modelData.y - cp.y
                    var dz = modelData.z - cp.z
                    return Math.sqrt(dx * dx + dy * dy + dz * dz)
                }
                visible: proj.z > 0.0 && proj.x > -90 && proj.x < root.width + 90 &&
                         proj.y > -30 && proj.y < root.height + 30 &&
                         (modelData.selected || modelData.neighbor || distToCam < 1350.0)
                opacity: modelData.selected ? 1.0 :
                         (modelData.neighbor ? 0.96 :
                         Math.max(0.35, Math.min(0.95, modelData.opacity * (1.28 - distToCam / 1500.0))))
                x: Math.max(8, Math.min(root.width - plate.width - 8, Math.round(proj.x - plate.width * 0.5)))
                y: Math.max(8, Math.min(root.height - plate.height - 34, Math.round(proj.y + 2)))

                Rectangle {
                    id: plate
                    width: nameLabel.implicitWidth + 14
                    height: nameLabel.implicitHeight + 6
                    radius: 8
                    color: modelData.selected ? "#f22e2115" : "#d916100d"
                    border.width: modelData.selected ? 1.5 : 1.0
                    border.color: modelData.selected ? "#f6d37b" : modelData.accentHex

                    Text {
                        id: nameLabel
                        anchors.centerIn: parent
                        text: modelData.labelText
                        color: modelData.selected ? "#fff4d6" : "#f0e2d0"
                        font.pixelSize: modelData.selected ? 12 : 11
                        font.weight: modelData.selected ? Font.Bold : Font.DemiBold
                    }
                }
            }
        }
    }

    // Subtle bottom-right interactive camera hint overlay.
    Rectangle {
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 10
        width: Math.min(parent.width - 20, hintText.implicitWidth + 16)
        height: hintText.implicitHeight + 8
        radius: 6
        color: "#aa120d0a"
        border.color: "#4d3627"
        border.width: 1

        Text {
            id: hintText
            anchors.centerIn: parent
            width: Math.min(implicitWidth, root.width - 36)
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            text: "Drag: Orbit · Right-drag: Pan · Wheel: Zoom · Click: Select · 0 Fit · 1 Front · 2 3/4 · 3 Top · L Labels"
            color: "#bfa992"
            font.pixelSize: 10
        }
    }

    // Says what is missing while the index or the §7 graph has not arrived.
    Rectangle {
        id: emptyBanner
        z: 6
        visible: graph3dController.emptyMessage !== ""
        anchors.centerIn: parent
        width: Math.min(parent.width - 48, 480)
        height: emptyText.implicitHeight + 36
        radius: 10
        color: "#e6140f0c"
        border.color: "#d9a74a"
        border.width: 1

        Text {
            id: emptyText
            anchors.fill: parent
            anchors.margins: 16
            text: graph3dController.emptyMessage
            wrapMode: Text.WordWrap
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            color: "#f6e7d4"
            font.pixelSize: 14
        }
    }
}
