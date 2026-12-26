import type { ReactNode } from 'react';

type Tone = 'neutral' | 'brand' | 'gain' | 'loss' | 'warn';

const toneClasses: Record<Tone, string> = {
  neutral: 'bg-gray-100 text-ink-700 border-gray-200',
  brand: 'bg-brand-50 text-brand-700 border-brand-100',
  gain: 'bg-gain-bg text-[#067647] border-gain-border',
  loss: 'bg-loss-bg text-[#b42318] border-loss-border',
  warn: 'bg-warn-bg text-warn border-warn-border',
};

interface BadgeProps {
  children: ReactNode;
  tone?: Tone;
  className?: string;
  dot?: boolean;
}

export function Badge({ children, tone = 'neutral', className = '', dot = false }: BadgeProps) {
  return (
    <span className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-medium border ${toneClasses[tone]} ${className}`.trim()}>
      {dot && <span className="w-1.5 h-1.5 rounded-full bg-current" aria-hidden="true" />}
      {children}
    </span>
  );
}
