import { useEffect, useRef, useState } from "react";
import { useReducedMotion } from "../../../hooks/useReducedMotion";
import { useAppSelector } from "../../../libraries/redux/store/hooks";
import "../../../styles/arcane-deck.css";

declare global {
  interface Window {
    __SCENE_READY__?: boolean;
    __seek?: (time: number) => void;
  }
}

/** Lazy, decorative concept art. The semantic hero remains ordinary DOM content. */
export function ArcaneDeckHero() {
  const mountRef = useRef<HTMLDivElement | null>(null);
  const [ready, setReady] = useState(false);
  const reducedMotion = useReducedMotion();
  const theme = useAppSelector((state) => state.app.theme);
  const captureMode = new URLSearchParams(window.location.search).has("t");

  useEffect(() => {
    const mount = mountRef.current;
    if (!mount) return;
    let disposed = false;
    let cleanup: (() => void) | undefined;
    setReady(false);
    window.__SCENE_READY__ = false;

    import("../../../scenes/arcaneDeckScene")
      .then(({ mountArcaneDeckScene }) => {
        if (disposed) return;
        cleanup = mountArcaneDeckScene(mount, {
          reducedMotion,
          theme,
          onReady: () => {
            if (!disposed) {
              setReady(true);
              window.__SCENE_READY__ = true;
            }
          },
        });
      })
      .catch(() => {
        if (!disposed) setReady(false);
      });

    return () => {
      disposed = true;
      cleanup?.();
      delete window.__seek;
      window.__SCENE_READY__ = false;
    };
  }, [reducedMotion, theme]);

  return (
    <div className={`arcane-deck-hero${ready ? " is-enhanced" : ""}${captureMode ? " is-capture" : ""}`} aria-hidden="true">
      <div className="arcane-deck-fallback">
        <span className="fallback-orbit fallback-orbit-a" />
        <span className="fallback-orbit fallback-orbit-b" />
        <span className="fallback-card fallback-card-back" />
        <span className="fallback-card fallback-card-mid" />
        <span className="fallback-card fallback-card-front"><span>♠</span></span>
        <i className="fallback-petal fallback-petal-a" />
        <i className="fallback-petal fallback-petal-b" />
        <i className="fallback-petal fallback-petal-c" />
      </div>
      <div ref={mountRef} className="arcane-deck-canvas" />
      <div className="arcane-deck-caption"><span /> ARCANE STUDY · 01 <span /></div>
    </div>
  );
}
