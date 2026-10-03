/**
 * Tiny flat trend line for KPI tiles: one inline SVG polyline in
 * `currentColor`, no axes, fill or animation. Renders nothing with fewer
 * than two points. Decorative; the tile value carries the number.
 */
export function Sparkline({
  values,
  className,
}: {
  values: number[];
  className?: string;
}) {
  if (values.length < 2) return null;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const span = max - min || 1;
  const step = 96 / (values.length - 1);
  const points = values
    .map((v, i) => {
      const x = i * step;
      const y = max === min ? 16 : 30 - ((v - min) / span) * 28;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(" ");
  return (
    <svg
      aria-hidden
      viewBox="0 0 96 32"
      preserveAspectRatio="none"
      className={className ?? "h-8 w-24"}
    >
      <polyline
        points={points}
        fill="none"
        stroke="currentColor"
        strokeWidth={1.75}
        strokeLinecap="round"
        strokeLinejoin="round"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}
