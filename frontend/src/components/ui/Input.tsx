import { forwardRef, useState, type InputHTMLAttributes, type ReactNode } from 'react';
import { Eye, EyeOff } from 'lucide-react';
import { cn } from '@/utils/formatters';

export interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label?: string;
  error?: string;
  helperText?: string;
  rightLabel?: ReactNode;
  leftIcon?: ReactNode;
  enablePasswordToggle?: boolean;
}

export const Input = forwardRef<HTMLInputElement, InputProps>(
  (
    {
      label,
      error,
      helperText,
      rightLabel,
      leftIcon,
      enablePasswordToggle = false,
      type = 'text',
      className,
      id,
      ...props
    },
    ref
  ) => {
    const [showPassword, setShowPassword] = useState(false);
    const inputId = id || props.name || label?.toLowerCase().replace(/\s+/g, '-');
    const resolvedType = enablePasswordToggle ? (showPassword ? 'text' : 'password') : type;

    return (
      <div className="w-full">
        {(label || rightLabel) && (
          <div className="mb-1.5 flex items-center justify-between gap-2">
            {label && (
              <label
                htmlFor={inputId}
                className="block text-xs font-semibold text-ink-primary"
              >
                {label}
              </label>
            )}
            {rightLabel}
          </div>
        )}
        <div className="relative flex items-center">
          {leftIcon && (
            <span className="pointer-events-none absolute left-3.5 text-ink-muted">
              {leftIcon}
            </span>
          )}
          <input
            ref={ref}
            id={inputId}
            type={resolvedType}
            aria-invalid={Boolean(error)}
            className={cn(
              'h-11 w-full rounded-xl border bg-white px-3.5 text-sm text-ink-primary placeholder:text-ink-muted transition-colors focus:outline-none focus:ring-2 focus:ring-offset-0',
              leftIcon && 'pl-10',
              enablePasswordToggle && 'pr-11',
              error
                ? 'border-[#DC2626] bg-[#FEF2F2] focus:border-[#DC2626] focus:ring-[#FCA5A5]'
                : 'border-stone-input focus:border-editorial-blue focus:ring-editorial-blueTint',
              className
            )}
            {...props}
          />
          {enablePasswordToggle && (
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? 'Hide password' : 'Show password'}
              className="absolute right-3 rounded-lg p-1 text-ink-muted hover:bg-canvas-subtle hover:text-ink-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-editorial-blue"
            >
              {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          )}
        </div>
        {error ? (
          <p role="alert" className="mt-1.5 text-xs font-medium text-[#DC2626]">
            {error}
          </p>
        ) : helperText ? (
          <p className="mt-1.5 text-xs text-ink-muted">{helperText}</p>
        ) : null}
      </div>
    );
  }
);

Input.displayName = 'Input';
