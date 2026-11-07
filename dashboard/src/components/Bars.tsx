export function Bars({ rows }: { rows: { label: string; value: number }[] }) {
  const shown = rows.filter((row) => row.value >= 0).slice(0, 12);
  if (shown.length === 0) return <p className="muted">No rows yet.</p>;
  const peak = Math.max(...shown.map((row) => row.value), 1);
  const width = 460;
  const height = 180;
  const topPad = 24;
  const chartBottom = 142;
  const maxBarHeight = chartBottom - topPad;
  const gap = 10;
  const barWidth = Math.max(14, (width - gap * (shown.length + 1)) / shown.length);

  return (
    <svg viewBox={`0 0 ${width} ${height}`} width="100%" height="180" role="img" aria-label="Bar chart">
      {[0.25, 0.5, 0.75, 1].map((ratio) => {
        const y = chartBottom - maxBarHeight * ratio;
        return (
          <line
            key={ratio}
            x1={gap}
            x2={width - gap}
            y1={y}
            y2={y}
            stroke="var(--line)"
            strokeDasharray="3 3"
            strokeWidth="1"
          />
        );
      })}
      <line x1={gap} x2={width - gap} y1={chartBottom} y2={chartBottom} stroke="var(--line-strong)" strokeWidth="1" />
      {shown.map((row, index) => {
        const barHeight = Math.max((row.value / peak) * maxBarHeight, row.value > 0 ? 3 : 0);
        const x = gap + index * (barWidth + gap);
        const y = chartBottom - barHeight;
        const shortLabel = row.label.length > 10 ? `${row.label.slice(0, 9)}…` : row.label;
        return (
          <g key={row.label}>
            <title>{`${row.label}: ${row.value.toLocaleString()}`}</title>
            <rect x={x} y={y} width={barWidth} height={barHeight} rx={3} fill="var(--accent)" />
            <text
              x={x + barWidth / 2}
              y={Math.max(12, y - 5)}
              textAnchor="middle"
              fill="var(--ok)"
              fontSize="10"
              fontWeight="600"
            >
              {row.value.toLocaleString()}
            </text>
            <text x={x + barWidth / 2} y={chartBottom + 16} textAnchor="middle" fill="var(--muted)" fontSize="10">
              {shortLabel}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
