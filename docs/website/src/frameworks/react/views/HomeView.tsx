import { useEffect, useRef } from "react";
import { Link } from "react-router-dom";
import { useReducedMotion } from "../../../hooks/useReducedMotion";
import { ArcaneDeckHero } from "../components/ArcaneDeckHero";

const WEEKS = [
  {
    title: "Week 1 — Rules on paper, skeleton in code",
    date: "12–18 Oct 2026 · Gate G1",
    desc: "Two 20-card paper prototypes (P-A Allure, P-B Stance), rules-v0.md, and the keep/wipe review of game/. G1 passes when both paper prototypes finish a fight with no rules arguments and CI is green on game/ with Godot 4.7.2.",
  },
  {
    title: "Week 2 — Rules core and simulation harness",
    date: "19–25 Oct 2026 · Gate G2",
    desc: "rules_core v0 in C++20 (data-driven JSON cards, seeded RNG, pure step(state, action) API) plus the rp_sim headless CLI. G2 passes at ≥1,000 complete games/min on one core with byte-identical replay logs from the same seed.",
  },
  {
    title: "Week 3 — Both prototypes digital, first experiment",
    date: "26 Oct–1 Nov 2026 · Gate G3",
    desc: "P-A Allure and P-B Stance implemented in rules_core, JSONL telemetry, and EXP-001: is the Allure meter a real decision? G3 passes when both prototypes play a 3-fight run digitally and EXP-001 is logged with a result.",
  },
  {
    title: "Week 4 — Playtests and the month-one decision",
    date: "2–8 Nov 2026 · Gate G4 (month-one exit)",
    desc: "Cross-play, 3–5 adult playtesters in counterbalanced order, and HOOK-001.md: keep A, keep B, or fuse them. G4 passes at ≥4/5 median “I wanted another run” and ≥3/5 testers explaining the hook in one sentence.",
  },
];

const NUM_PETALS = 40;
function seededRandom(seed: number) {
  return () => {
    seed |= 0;
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
class Petal {
  x = 0;
  y = 0;
  size = 0;
  speedX = 0;
  speedY = 0;
  rotation = 0;
  rotationSpeed = 0;
  opacity = 0;
  constructor(private width: number, private height: number, private random: () => number) {
    this.reset();
    this.y = this.random() * height;
  }
  reset() {
    this.x = this.random() * this.width;
    this.y = -20;
    this.size = this.random() * 8 + 6;
    this.speedY = this.random() * 1.5 + 0.8;
    this.speedX = this.random() * 1.5 - 0.5;
    this.rotation = this.random() * 360;
    this.rotationSpeed = this.random() * 1.5 - 0.75;
    this.opacity = this.random() * 0.4 + 0.3;
  }
  update(delta: number) {
    this.y += this.speedY * delta;
    this.x += (this.speedX + Math.sin(this.y / 30) * 0.5) * delta;
    this.rotation += this.rotationSpeed * delta;
    if (this.y > this.height + 20 || this.x > this.width + 20 || this.x < -20) this.reset();
  }
  draw(ctx: CanvasRenderingContext2D) {
    ctx.save();
    ctx.translate(this.x, this.y);
    ctx.rotate((this.rotation * Math.PI) / 180);
    ctx.beginPath();
    ctx.moveTo(0, 0);
    ctx.bezierCurveTo(-this.size, -this.size / 2, -this.size / 2, -this.size * 1.5, 0, -this.size);
    ctx.bezierCurveTo(this.size / 2, -this.size * 1.5, this.size, -this.size / 2, 0, 0);
    ctx.fillStyle = `rgba(255,183,197,${this.opacity})`;
    ctx.fill();
    ctx.restore();
  }
}

export default function HomeView() {
  const canvasRef = useRef<HTMLCanvasElement | null>(null);
  const reducedMotion = useReducedMotion();
  useEffect(() => {
    const canvas = canvasRef.current;
    if (!canvas) return;
    const ctx = canvas.getContext("2d");
    if (!ctx) return;
    const captureMode = new URLSearchParams(window.location.search).has("t");
    let width = 0, height = 0, raf = 0, last = 0;
    const random = seededRandom(0x50e7a1);
    let petals: Petal[] = [];
    const resize = () => {
      const ratio = Math.min(devicePixelRatio || 1, 1.5);
      width = window.innerWidth;
      height = window.innerHeight;
      canvas.width = width * ratio;
      canvas.height = height * ratio;
      canvas.style.width = `${width}px`;
      canvas.style.height = `${height}px`;
      ctx.setTransform(ratio, 0, 0, ratio, 0, 0);
    };
    const draw = (advance: boolean, delta = 1) => {
      ctx.clearRect(0, 0, width, height);
      petals.forEach((petal) => {
        if (advance) petal.update(delta);
        petal.draw(ctx);
      });
    };
    const animate = (now: number) => {
      const delta = last ? Math.min((now - last) / 16.667, 2) : 1;
      last = now;
      draw(true, delta);
      raf = requestAnimationFrame(animate);
    };
    const visibility = () => {
      cancelAnimationFrame(raf);
      last = 0;
      if (!document.hidden && !reducedMotion && !captureMode) raf = requestAnimationFrame(animate);
    };
    resize();
    petals = Array.from({ length: NUM_PETALS }, () => new Petal(width, height, random));
    draw(false);
    window.addEventListener("resize", resize);
    document.addEventListener("visibilitychange", visibility);
    if (!reducedMotion && !captureMode) raf = requestAnimationFrame(animate);
    return () => {
      cancelAnimationFrame(raf);
      window.removeEventListener("resize", resize);
      document.removeEventListener("visibilitychange", visibility);
    };
  }, [reducedMotion]);

  return (
    <div className="home">
      <canvas ref={canvasRef} className="blossoms-canvas" aria-hidden="true" />
      <section className="hero-section">
        <div className="hero-overlay" />
        <div className="hero-content">
          <div className="badge">ROGUE PLAY · DEVELOPMENT PORTAL</div>
          <h1>Rogue Play</h1>
          <p className="hero-desc">
            An anime roguelike deckbuilder for desktop (Steam). A Godot 4.7.2 + GDScript client drives a deterministic C++20 rules core via GDExtension, built around a month-one prototype sprint.
          </p>
          <div className="hero-actions">
            <Link to="/docs" className="btn btn-primary">Browse Documentation</Link>
            <Link to="/dashboard" className="btn btn-secondary">Dashboard</Link>
          </div>
        </div>
        <ArcaneDeckHero />
      </section>
      <div className="container">
        <section className="roadmap-section">
          <h2 className="section-title">Month One — Prototype Sprint</h2>
          <p style={{ color: "var(--text-muted)", maxWidth: "46rem" }}>
            Month one starts Monday 12 October 2026, sized for ~22 h/week across the two owners (U: 10–15 h/week, P2: ≤10 h/week). Scope: one character, 20 cards per prototype (12 shared primitives + 8 hook cards), a 10-card starting deck, 3 enemies and 1 elite. Every gate is checked on the Sunday of its week.
          </p>
          <div className="timeline">
            {WEEKS.map((week, idx) => (
              <div className="timeline-item" key={idx}>
                <div className="timeline-badge">{idx + 1}</div>
                <div className="timeline-panel panel">
                  <h3>{week.title}</h3>
                  <span className="timeline-date">{week.date}</span>
                  <p>{week.desc}</p>
                </div>
              </div>
            ))}
          </div>
        </section>
        <section className="roadmap-section">
          <h2 className="section-title">The Two Prototypes</h2>
          <div style={{ display: "grid", gap: "1rem", gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))" }}>
            <div className="panel">
              <h3 style={{ marginTop: 0 }}>P-A — “Allure meter”</h3>
              <p style={{ color: "var(--text-muted)" }}>
                Hook (f): adult content as a mechanic. A neutral rules-level Allure meter (0–10) drives a Composure/Abandon state and threshold events that cards read. EXP-001 tests whether the meter creates real decisions or is decoration.
              </p>
            </div>
            <div className="panel">
              <h3 style={{ marginTop: 0 }}>P-B — “Stance-weaving duelist”</h3>
              <p style={{ color: "var(--text-muted)" }}>
                Hook (c): every card has two faces, and the stance picks which one fires. The binary stance state carries the Allure/Composure tension as its own hook.
              </p>
            </div>
          </div>
          <p style={{ color: "var(--text-muted)", maxWidth: "46rem", marginTop: "1rem" }}>
            Both prototypes are throwaway and paper-first; the gate G4 decision (HOOK-001.md) keeps A, keeps B, or fuses them.
          </p>
        </section>
        <section className="roadmap-section">
          <h2 className="section-title">Adult Content in the Base Game</h2>
          <div className="panel">
            <p style={{ marginTop: 0, color: "var(--text-muted)" }}>
              Explicit adult content is part of the Steam/PC base game and may affect play. There is one game, not a separate Adults-Only DLC. Assets are tagged <strong>T0</strong> (no adult content), <strong>T1</strong> suggestive, and <strong>T2</strong> explicit. Every character is a consenting adult: no school settings and no minor-coded traits.
            </p>
          </div>
        </section>
        <section className="roadmap-section">
          <h2 className="section-title">Stack &amp; Current Status</h2>
          <div className="panel">
            <ul style={{ color: "var(--text-muted)", lineHeight: 1.7, marginBottom: 0 }}>
              <li><strong>Client:</strong> Godot 4.7.2 + GDScript, all code in <code>game/</code>; every card and UI string goes through Godot translation CSV keys from day one.</li>
              <li><strong>Rules:</strong> C++20 <code>rules_core</code> via GDExtension — deterministic, data-driven cards (JSON), a seeded SplitMix64 PRNG, and a pure <code>step(state, action)</code> API with a full replay log. Week-1 status: stub (state + pure step + seeded PRNG); no card data yet.</li>
              <li><strong>Harness:</strong> <code>rp_sim</code> headless CLI (<code>--seed --games --policy</code>) with random and greedy policies, writing JSONL results.</li>
              <li><strong>Platforms:</strong> desktop (Steam).</li>
              <li><strong>Data:</strong> no game runs, combat telemetry, or playtest batches exist yet — the dashboard routes are placeholders until the prototypes play digitally.</li>
            </ul>
          </div>
        </section>
      </div>
    </div>
  );
}
