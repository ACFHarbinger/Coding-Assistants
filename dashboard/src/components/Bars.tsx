export function Bars({ rows }: { rows: { label: string; value: number }[] }) {
  const shown = rows.filter((row) => row.value >= 0).slice(0, 12);
  if (shown.length === 0) return <p className="muted">No rows yet.</p>;
  const peak = Math.max(...shown.map((row) => row.value), 1);
  const width = 420;
  const height = 160;
  const gap = 8;
  const barWidth = (width - gap * (shown.length + 1)) / shown.length;
  return (
    <svg viewBox={`0 0 ${width} ${height}`} width="100%" height="160" role="img">
      {shown.map((row, index) => {
        const barHeight = (row.value / peak) * 110;
        const x = gap + index * (barWidth + gap);
        const y = 120 - barHeight;
        return (
          <g key={row.label}>
            <rect x={x} y={y} width={barWidth} height={barHeight} fill="#c4554a" />
            <text x={x + barWidth / 2} y={140} textAnchor="middle" fill="#b79a80" fontSize="10">
              {row.label}
            </text>
          </g>
        );
      })}
    </svg>
  );
}
