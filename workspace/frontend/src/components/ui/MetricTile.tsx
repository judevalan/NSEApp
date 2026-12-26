import type { ReactNode } from 'react';

interface MetricTileProps {
  label: string;
  value: string;
  hint?: string;
  icon?: ReactNode;
  tone?: 'default' | 'gain' | 'loss';
}

const toneValue: Record<string, string> = {
  default: 'text-ink-900',
  gain: 'text-gain',
  loss: 'text-loss',
};

export function MetricTile({ label, value, hint, icon, tone = 'default' }: MetricTileProps) {
  return (
    <div className="bg-surface border border-border rounded-xl p-4 shadow-[var(--shadow-card)]">
      <div className="flex items-center justify-between gap-2 mb-3">
        <span className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500">{label}</span>
        {icon && <span className="text-ink-400">{icon}</span>}
      </div>
      <div className={`text-[22px] leading-7 font-semibold tracking-[-0.01em] tabular-nums ${toneValue[tone]}`}>{value}</div>
      {hint && <div className="mt-1.5 text-xs text-ink-500">{hint}</div>}
    </div>
  );
}
