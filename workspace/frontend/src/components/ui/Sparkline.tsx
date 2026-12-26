interface SparklineProps {
  values: number[];
  positive?: boolean;
  width?: number;
  height?: number;
  className?: string;
}

// Decorative sparkline; a textual change label accompanies it.
export function Sparkline({ values, positive = true, width = 96, height = 32, className = '' }: SparklineProps) {
  if (values.length < 2) return <div style={{ width, height }} className={className} aria-hidden="true" />;
  const min = Math.min(...values);
  const max = Math.max(...values);
  const range = max - min || 1;
  const points = values
    .map((v, i) => {
      const x = (i / (values.length - 1)) * width;
      const y = height - ((v - min) / range) * (height - 4) - 2;
      return `${x.toFixed(1)},${y.toFixed(1)}`;
    })
    .join(' ');
  const color = positive ? '#059669' : '#dc2626';
  return (
    <svg width={width} height={height} viewBox={`0 0 ${width} ${height}`} className={className} aria-hidden="true" focusable="false">
      <polyline points={points} fill="none" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}
