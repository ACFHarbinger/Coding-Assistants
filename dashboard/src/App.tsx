import { useEffect, useState } from "react";
import { getJson } from "./api";
import { Blind } from "./screens/Blind";
import { Curate } from "./screens/Curate";
import { Drafts } from "./screens/Drafts";
import { Economy } from "./screens/Economy";
import { Editor } from "./screens/Editor";
import { Gallery } from "./screens/Gallery";
import { Library } from "./screens/Library";
import { Overview } from "./screens/Overview";
import { Presets } from "./screens/Presets";
import { Provenance } from "./screens/Provenance";
import { Report } from "./screens/Report";
import { Review } from "./screens/Review";
import { Stats } from "./screens/Stats";
import { Studio } from "./screens/Studio";
import { Training } from "./screens/Training";

const LINKS: { id: string; label: string }[] = [
  { id: "", label: "Overview" },
  { id: "review", label: "Review" },
  { id: "blind", label: "Blind pairs" },
  { id: "gallery", label: "Gallery" },
  { id: "curate", label: "Curate" },
  { id: "editor", label: "Editor" },
  { id: "library", label: "Library" },
  { id: "drafts", label: "Drafts" },
  { id: "training", label: "Training" },
  { id: "provenance", label: "Provenance" },
  { id: "presets", label: "Presets" },
  { id: "report", label: "Report" },
  { id: "stats", label: "Stats" },
  { id: "economy", label: "Economy" },
  { id: "studio", label: "Studio" },
];

function currentRoute(): string {
  const name = window.location.hash.replace(/^#\/?/, "").split("/")[0] || "";
  return LINKS.some((link) => link.id === name) ? name : "";
}

export function App() {
  const [route, setRoute] = useState(currentRoute);
  const [health, setHealth] = useState("checking the desk");

  useEffect(() => {
    const onHash = () => setRoute(currentRoute());
    window.addEventListener("hashchange", onHash);
    return () => window.removeEventListener("hashchange", onHash);
  }, []);

  useEffect(() => {
    getJson<{ ok: boolean; service: string }>("/health")
      .then((body) => setHealth(body.ok ? body.service : "desk reported a problem"))
      .catch((error: unknown) => setHealth(error instanceof Error ? error.message : "desk is not reachable"));
  }, []);

  return (
    <div className="app">
      <nav>
        <h1>Rogue Play desk</h1>
        {LINKS.map((link) => (
          <a key={link.id || "home"} href={`#/${link.id}`} aria-current={route === link.id ? "page" : undefined}>
            {link.label}
          </a>
        ))}
      </nav>
      <main>
        <header className="bar">
          <strong>Rogue Play control</strong>
          <span className="muted">{health}</span>
        </header>
        {route === "" && <Overview />}
        {route === "review" && <Review />}
        {route === "blind" && <Blind />}
        {route === "gallery" && <Gallery />}
        {route === "curate" && <Curate />}
        {route === "editor" && <Editor />}
        {route === "library" && <Library />}
        {route === "drafts" && <Drafts />}
        {route === "training" && <Training />}
        {route === "provenance" && <Provenance />}
        {route === "presets" && <Presets />}
        {route === "report" && <Report />}
        {route === "stats" && <Stats />}
        {route === "economy" && <Economy />}
        {route === "studio" && <Studio />}
      </main>
    </div>
  );
}
