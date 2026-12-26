import type { ReactNode } from 'react';

interface EmptyStateProps {
  icon?: ReactNode;
  title: string;
  description?: string;
  action?: ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="bg-surface border border-border rounded-[var(--radius-card)] px-6 py-12 text-center shadow-[var(--shadow-card)]">
      {icon && <div className="mx-auto mb-4 w-12 h-12 rounded-full bg-gray-100 flex items-center justify-center text-ink-400">{icon}</div>}
      <h3 className="text-base font-semibold text-ink-900">{title}</h3>
      {description && <p className="mt-2 text-sm text-ink-500 max-w-md mx-auto">{description}</p>}
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}
