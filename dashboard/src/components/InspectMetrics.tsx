import type { DiffMetrics } from "../inspect/metrics";

type Row = { key: keyof DiffMetrics; label: string; fmt: (v: number) => string; tip: string };

const ROWS: Row[] = [
  { key: "mae", label: "MAE", fmt: (v) => v.toFixed(2), tip: "Mean absolute pixel error (0-255, lower is closer); it treats every pixel alike, so one big local change and a faint global shift can score the same." },
  { key: "psnr", label: "PSNR dB", fmt: (v) => (Number.isFinite(v) ? v.toFixed(2) : "inf"), tip: "Signal-to-noise from squared error (higher is closer); it ignores structure, so a one-pixel shift of sharp lines can look terrible." },
  { key: "ssim", label: "SSIM", fmt: (v) => v.toFixed(4), tip: "Local structure similarity (1 is identical); it misleads on flat cels, where nearly every window is constant and scores high whatever the line work did." },
  { key: "gmsd", label: "GMSD", fmt: (v) => v.toFixed(4), tip: "Gradient magnitude deviation (0 is identical, lower is better); it follows edges and line art, but says nothing about colour." },
  { key: "deltaE", label: "Delta E", fmt: (v) => v.toFixed(2), tip: "Mean CIELAB colour distance (about 2 is barely visible); it measures colour only and cannot see blur or misplaced lines." },
  { key: "changedPct", label: "Changed %", fmt: (v) => `${v.toFixed(2)}%`, tip: "Share of pixels that differ beyond a small threshold; it says how much moved, not whether the change is good." },
];

type Props = { metrics: DiffMetrics | null; resized: boolean; sizeNotice: string; error: string };

export function InspectMetrics({ metrics, resized, sizeNotice, error }: Props) {
  return (
    <section className="inspect-metrics" aria-label="Metrics">
      <h3>Metrics{resized ? " (resized)" : ""}</h3>
      <p className="muted inspect-advisory">Advisory: your rating is the verdict. These numbers only show where to look.</p>
      {sizeNotice && <p className="inspect-notice" role="status">{sizeNotice}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      {metrics ? (
        <table>
          <tbody>
            {ROWS.map((row) => (
              <tr key={row.key} title={row.tip}>
                <th scope="row" title={row.tip} tabIndex={0} aria-label={`${row.label}: ${row.tip}`}>{row.label}</th>
                <td>{row.fmt(metrics[row.key])}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : (
        !error && <p className="muted">Choose both A and B to compute metrics.</p>
      )}
    </section>
  );
}
