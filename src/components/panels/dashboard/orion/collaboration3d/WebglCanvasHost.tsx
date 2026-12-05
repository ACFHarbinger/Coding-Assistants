/**
 * Canvas host for the 3D collaboration template (#387).
 * Owns mount, context loss, hidden-tab and off-screen pause, reduced motion,
 * and the pixel-ratio cap. The scene mounter is replaceable; this host is not.
 */
import { useEffect, useRef } from "react";
import { cappedPixelRatio, orbitLoopAllowed } from "./orbitPolicy";
import { mountWebglScene, type WebglMount, type WebglPick } from "./mountWebglScene";
import type { CollaborationScene } from "./sceneModel";

const ORBIT_RADIANS_PER_FRAME = 0.008;

export interface WebglCanvasHostProps {
  model: CollaborationScene;
  orbit: boolean;
  reducedMotion: boolean;
  onUnavailable: (reason: "webgl-context" | "webgl-context-lost") => void;
  onPick: (hit: WebglPick, button: "left" | "right") => void;
  /** Defaults to the collaboration scene. Tests pass a fake mounter. */
  mountScene?: (canvas: HTMLCanvasElement, model: CollaborationScene) => WebglMount;
}

export function WebglCanvasHost({
  model,
  orbit,
  reducedMotion,
  onUnavailable,
  onPick,
  mountScene = mountWebglScene,
}: WebglCanvasHostProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null);
  const mountRef = useRef<WebglMount | null>(null);
  const modelRef = useRef(model);
  const orbitRef = useRef(orbit);
  const reducedRef = useRef(reducedMotion);
  const onScreenRef = useRef(true);
  const frameRef = useRef(0);
  const angleRef = useRef(0);
  const onUnavailableRef = useRef(onUnavailable);
  const onPickRef = useRef(onPick);
  const syncRef = useRef<() => void>(() => {});
  modelRef.current = model;
  orbitRef.current = orbit;
  reducedRef.current = reducedMotion;
  onUnavailableRef.current = onUnavailable;
  onPickRef.current = onPick;

  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    let mount: WebglMount;
    try {
      mount = mountScene(canvas, modelRef.current);
    } catch {
      onUnavailableRef.current("webgl-context");
      return;
    }
    mountRef.current = mount;
    const paintSize = () => {
      mount.resize(canvas.clientWidth || 640, canvas.clientHeight || 420, cappedPixelRatio(window.devicePixelRatio));
    };
    paintSize();
    mount.render();

    const stop = () => {
      if (!frameRef.current) return;
      cancelAnimationFrame(frameRef.current);
      frameRef.current = 0;
    };
    const tick = () => {
      frameRef.current = 0;
      if (!orbitLoopAllowed({
        orbit: orbitRef.current,
        visible: document.visibilityState !== "hidden" && onScreenRef.current,
        reducedMotion: reducedRef.current,
      })) return;
      angleRef.current += ORBIT_RADIANS_PER_FRAME;
      mount.setOrbitAngle(angleRef.current);
      mount.render();
      frameRef.current = requestAnimationFrame(tick);
    };
    const sync = () => {
      const allowed = orbitLoopAllowed({
        orbit: orbitRef.current,
        visible: document.visibilityState !== "hidden" && onScreenRef.current,
        reducedMotion: reducedRef.current,
      });
      if (!allowed) {
        stop();
        return;
      }
      if (!frameRef.current) frameRef.current = requestAnimationFrame(tick);
    };
    syncRef.current = sync;

    const onVisibility = () => sync();
    document.addEventListener("visibilitychange", onVisibility);

    let observer: IntersectionObserver | null = null;
    if (typeof IntersectionObserver === "function") {
      observer = new IntersectionObserver((entries) => {
        onScreenRef.current = entries.some((entry) => entry.isIntersecting);
        sync();
      });
      observer.observe(canvas);
    }
    let resizeObserver: ResizeObserver | null = null;
    if (typeof ResizeObserver === "function") {
      resizeObserver = new ResizeObserver(() => {
        paintSize();
        if (!frameRef.current) mount.render();
      });
      resizeObserver.observe(canvas);
    }

    const onLost = (event: Event) => {
      event.preventDefault();
      stop();
      onUnavailableRef.current("webgl-context-lost");
    };
    canvas.addEventListener("webglcontextlost", onLost);
    sync();

    return () => {
      stop();
      syncRef.current = () => {};
      canvas.removeEventListener("webglcontextlost", onLost);
      document.removeEventListener("visibilitychange", onVisibility);
      observer?.disconnect();
      resizeObserver?.disconnect();
      mount.dispose();
      mountRef.current = null;
    };
  }, [mountScene]);

  useEffect(() => {
    mountRef.current?.update(model);
    if (!frameRef.current) mountRef.current?.render();
  }, [model]);

  useEffect(() => {
    syncRef.current();
  }, [orbit, reducedMotion]);

  const pickAt = (clientX: number, clientY: number, button: "left" | "right") => {
    const hit = mountRef.current?.pick(clientX, clientY);
    if (hit) onPickRef.current(hit, button);
  };

  return (
    <canvas
      ref={canvasRef}
      data-testid="orion-collaboration-canvas"
      aria-label="3D collaboration graph"
      style={{ width: "100%", height: "420px", display: "block", touchAction: "none" }}
      onClick={(event) => {
        if (event.button !== 0) return;
        pickAt(event.clientX, event.clientY, "left");
      }}
      onContextMenu={(event) => {
        event.preventDefault();
        pickAt(event.clientX, event.clientY, "right");
      }}
    />
  );
}
