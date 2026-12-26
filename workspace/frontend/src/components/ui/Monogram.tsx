interface MonogramProps {
  text: string;
  size?: 'sm' | 'md' | 'lg';
  tone?: 'brand' | 'neutral';
}

const sizes = {
  sm: 'w-8 h-8 text-[11px] rounded-lg',
  md: 'w-10 h-10 text-xs rounded-xl',
  lg: 'w-12 h-12 text-sm rounded-xl',
};

export function Monogram({ text, size = 'md', tone = 'brand' }: MonogramProps) {
  const letters = text.replace(/[^A-Za-z0-9]/g, '').slice(0, 2).toUpperCase() || '?';
  const toneClass = tone === 'brand'
    ? 'bg-brand-50 text-brand-700 border-brand-100'
    : 'bg-gray-100 text-ink-700 border-gray-200';
  return (
    <div className={`${sizes[size]} ${toneClass} border flex items-center justify-center font-semibold shrink-0`} aria-hidden="true">
      {letters}
    </div>
  );
}
