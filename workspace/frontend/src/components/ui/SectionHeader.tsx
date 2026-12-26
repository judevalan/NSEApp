import type { ReactNode } from 'react';

interface SectionHeaderProps {
  eyebrow?: string;
  title: string;
  description?: string;
  action?: ReactNode;
  icon?: ReactNode;
}

export function SectionHeader({ eyebrow, title, description, action, icon }: SectionHeaderProps) {
  return (
    <div className="flex flex-wrap items-start justify-between gap-4 mb-5">
      <div className="min-w-0">
        {eyebrow && (
          <p className="text-[11px] font-semibold uppercase tracking-[0.08em] text-ink-500 mb-1.5">{eyebrow}</p>
        )}
        <div className="flex items-center gap-2.5">
          {icon && <span className="text-ink-500 shrink-0">{icon}</span>}
          <h2 className="text-[18px] leading-6 font-semibold text-ink-900 tracking-[-0.01em]">{title}</h2>
        </div>
        {description && <p className="mt-1.5 text-sm text-ink-500 max-w-2xl">{description}</p>}
      </div>
      {action && <div className="shrink-0">{action}</div>}
    </div>
  );
}
