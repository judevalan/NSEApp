interface LogoProps {
  size?: 'sm' | 'md';
  light?: boolean;
}

export function Logo({ size = 'md', light = false }: LogoProps) {
  const mark = size === 'sm' ? 'w-7 h-7 text-[11px]' : 'w-8 h-8 text-xs';
  const word = size === 'sm' ? 'text-lg' : 'text-xl';
  return (
    <div className="flex items-center gap-2.5">
      <div className={`${mark} rounded-lg bg-brand-600 text-white flex items-center justify-center font-bold tracking-tight shadow-sm`} aria-hidden="true">
        N
      </div>
      <span className={`${word} font-semibold tracking-[-0.02em] ${light ? 'text-white' : 'text-ink-900'}`}>
        NSE<span className={light ? 'text-[#93b4ff]' : 'text-brand-600'}>App</span>
      </span>
    </div>
  );
}
