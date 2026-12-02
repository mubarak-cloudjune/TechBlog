import type { ReactNode } from 'react';
import { TONE_STYLES } from '@/constants/categories';
import type { PastelTone } from '@/types';
import { cn } from '@/utils/formatters';

interface BadgeProps {
  children: ReactNode;
  tone?: PastelTone;
  className?: string;
}

export function Badge({ children, tone = 'blue', className }: BadgeProps) {
  const styles = TONE_STYLES[tone];
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[11px] font-semibold uppercase tracking-wider',
        styles.badgeBg,
        styles.badgeText,
        className
      )}
    >
      {children}
    </span>
  );
}
