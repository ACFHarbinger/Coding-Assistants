/**
 * PlaceholderView — shared stand-in for every dashboard view.
 *
 * Rogue Play has no game data yet (no runs, no CI playtest batches, no
 * combat telemetry): the month-one prototypes are still in progress. Until
 * real Rogue Play data lands, each dashboard route renders this placeholder
 * so navigation stays intact.
 */
interface PlaceholderViewProps {
  title: string;
}

export const PLACEHOLDER_NOTE =
  "TBD (owner) — no Rogue Play data yet; month-one prototype in progress.";

export default function PlaceholderView({ title }: PlaceholderViewProps) {
  return (
    <div className="placeholder-view" style={{ padding: "2rem 0" }}>
      <div className="panel glass">
        <h1 style={{ margin: 0, fontSize: "1.5rem" }}>{title}</h1>
        <p
          role="status"
          style={{
            marginTop: "0.6rem",
            marginBottom: 0,
            color: "var(--text-muted)",
            fontSize: "0.9rem",
          }}
        >
          {PLACEHOLDER_NOTE}
        </p>
      </div>
    </div>
  );
}
