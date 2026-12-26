import type { ReactNode } from 'react';

interface CardProps {
  children: ReactNode;
  className?: string;
  as?: 'div' | 'section' | 'article';
  padding?: 'none' | 'sm' | 'md' | 'lg';
}

const paddingMap = {
  none: '',
  sm: 'p-4',
  md: 'p-5 sm:p-6',
  lg: 'p-6 sm:p-8',
};

export function Card({ children, className = '', as: Tag = 'div', padding = 'md' }: CardProps) {
  return (
    <Tag className={`bg-surface border border-border rounded-[var(--radius-card)] shadow-[var(--shadow-card)] ${paddingMap[padding]} ${className}`.trim()}>
      {children}
    </Tag>
  );
}
