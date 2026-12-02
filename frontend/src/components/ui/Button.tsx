import type { ButtonHTMLAttributes, ReactNode } from 'react';
import { Loader2 } from 'lucide-react';
import { cn } from '@/utils/formatters';

export interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'subtle' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
  leftIcon?: ReactNode;
  rightIcon?: ReactNode;
}

export function Button({
  variant = 'primary',
  size = 'md',
  isLoading = false,
  leftIcon,
  rightIcon,
  className,
  children,
  disabled,
  ...props
}: ButtonProps) {
  const variantClasses = {
    primary:
      'bg-editorial-blue text-white hover:bg-editorial-blueDark shadow-sm focus-visible:ring-editorial-blue',
    secondary:
      'bg-white text-ink-primary border border-stone-input hover:bg-canvas-subtle focus-visible:ring-editorial-blue',
    subtle:
      'bg-editorial-blueTint text-editorial-blueDark border border-[#DBEAFE] hover:bg-[#DBEAFE] focus-visible:ring-editorial-blue',
    ghost:
      'bg-transparent text-ink-secondary hover:bg-canvas-subtle hover:text-ink-primary focus-visible:ring-editorial-blue',
    danger:
      'bg-[#FEF2F2] text-[#DC2626] border border-[#FECACA] hover:bg-[#FEE2E2] focus-visible:ring-[#DC2626]',
  }[variant];

  const sizeClasses = {
    sm: 'h-9 px-3.5 text-xs',
    md: 'h-11 px-5 text-sm',
    lg: 'h-12 px-6 text-sm',
  }[size];

  return (
    <button
      disabled={disabled || isLoading}
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-full font-semibold transition-all duration-150 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-offset-2 disabled:cursor-not-allowed disabled:opacity-60',
        variantClasses,
        sizeClasses,
        className
      )}
      {...props}
    >
      {isLoading ? <Loader2 className="h-4 w-4 animate-spin" aria-hidden="true" /> : leftIcon}
      <span>{children}</span>
      {!isLoading && rightIcon}
    </button>
  );
}
