import type { Article, PastelTone } from '@/types';
import { TONE_STYLES } from '@/constants/categories';
import { cn } from '@/utils/formatters';

interface CoverIllustrationProps {
  variant: Article['coverIllustration'];
  tone: PastelTone;
  className?: string;
}

export function CoverIllustration({ variant, tone, className }: CoverIllustrationProps) {
  const styles = TONE_STYLES[tone];

  return (
    <div
      aria-hidden="true"
      className={cn(
        'relative overflow-hidden rounded-2xl border border-stone-border/70',
        styles.surfaceBg,
        className
      )}
    >
      <svg
        viewBox="0 0 400 200"
        className="h-full w-full object-cover"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          <pattern id={`grid-${variant}-${tone}`} width="24" height="24" patternUnits="userSpaceOnUse">
            <path d="M 24 0 L 0 0 0 24" stroke={styles.accent} strokeOpacity="0.08" strokeWidth="1" />
          </pattern>
        </defs>
        <rect width="400" height="200" fill={`url(#grid-${variant}-${tone})`} />

        {variant === 'neural' && (
          <g stroke={styles.accent} strokeOpacity="0.32" strokeWidth="1.5">
            <circle cx="96" cy="100" r="34" fill="#FFFFFF" fillOpacity="0.7" />
            <circle cx="200" cy="64" r="24" fill="#FFFFFF" fillOpacity="0.8" />
            <circle cx="200" cy="138" r="24" fill="#FFFFFF" fillOpacity="0.8" />
            <circle cx="304" cy="100" r="34" fill="#FFFFFF" fillOpacity="0.7" />
            <line x1="130" y1="90" x2="176" y2="68" />
            <line x1="130" y1="110" x2="176" y2="132" />
            <line x1="224" y1="68" x2="270" y2="90" />
            <line x1="224" y1="132" x2="270" y2="110" />
          </g>
        )}

        {variant === 'distributed' && (
          <g stroke={styles.accent} strokeOpacity="0.32" strokeWidth="1.5">
            <rect x="68" y="54" width="76" height="92" rx="14" fill="#FFFFFF" fillOpacity="0.78" />
            <rect x="162" y="42" width="76" height="116" rx="14" fill="#FFFFFF" fillOpacity="0.9" />
            <rect x="256" y="54" width="76" height="92" rx="14" fill="#FFFFFF" fillOpacity="0.78" />
            <path d="M144 88 H162 M238 88 H256 M144 114 H162 M238 114 H256" strokeDasharray="3 3" />
          </g>
        )}

        {variant === 'python' && (
          <g stroke={styles.accent} strokeOpacity="0.34" strokeWidth="1.5">
            <rect x="76" y="44" width="248" height="112" rx="16" fill="#FFFFFF" fillOpacity="0.82" />
            <rect x="98" y="66" width="94" height="10" rx="5" fill={styles.accent} fillOpacity="0.25" stroke="none" />
            <rect x="98" y="88" width="164" height="10" rx="5" fill={styles.accent} fillOpacity="0.18" stroke="none" />
            <rect x="118" y="110" width="136" height="10" rx="5" fill={styles.accent} fillOpacity="0.28" stroke="none" />
            <rect x="98" y="132" width="84" height="10" rx="5" fill={styles.accent} fillOpacity="0.15" stroke="none" />
          </g>
        )}

        {variant === 'cloud' && (
          <g stroke={styles.accent} strokeOpacity="0.32" strokeWidth="1.5">
            <circle cx="200" cy="100" r="64" fill="#FFFFFF" fillOpacity="0.55" />
            <circle cx="200" cy="100" r="40" fill="#FFFFFF" fillOpacity="0.85" />
            <circle cx="116" cy="68" r="14" fill="#FFFFFF" />
            <circle cx="284" cy="68" r="14" fill="#FFFFFF" />
            <circle cx="116" cy="134" r="14" fill="#FFFFFF" />
            <circle cx="284" cy="134" r="14" fill="#FFFFFF" />
          </g>
        )}

        {variant === 'security' && (
          <g stroke={styles.accent} strokeOpacity="0.34" strokeWidth="1.5">
            <path
              d="M200 38 L258 62 V104 C258 136 232 156 200 166 C168 156 142 136 142 104 V62 L200 38 Z"
              fill="#FFFFFF"
              fillOpacity="0.84"
            />
            <circle cx="200" cy="96" r="14" fill={styles.accent} fillOpacity="0.16" />
            <path d="M200 110 V126" strokeWidth="2.5" strokeLinecap="round" />
          </g>
        )}

        {variant === 'web' && (
          <g stroke={styles.accent} strokeOpacity="0.32" strokeWidth="1.5">
            <rect x="70" y="38" width="260" height="124" rx="16" fill="#FFFFFF" fillOpacity="0.85" />
            <line x1="70" y1="64" x2="330" y2="64" />
            <circle cx="88" cy="51" r="3.5" fill={styles.accent} fillOpacity="0.4" stroke="none" />
            <circle cx="100" cy="51" r="3.5" fill={styles.accent} fillOpacity="0.25" stroke="none" />
            <rect x="92" y="80" width="96" height="62" rx="10" fill={styles.accent} fillOpacity="0.12" stroke="none" />
            <rect x="202" y="80" width="106" height="26" rx="8" fill={styles.accent} fillOpacity="0.18" stroke="none" />
            <rect x="202" y="116" width="106" height="26" rx="8" fill={styles.accent} fillOpacity="0.10" stroke="none" />
          </g>
        )}
      </svg>
    </div>
  );
}
