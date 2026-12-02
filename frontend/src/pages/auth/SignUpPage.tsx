import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Lock, Mail, User } from 'lucide-react';
import { signUpSchema, type SignUpFormValues } from '@/schemas/validation';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { cn } from '@/utils/formatters';

function getPasswordStrength(password: string): number {
  let score = 0;
  if (password.length >= 10) score += 1;
  if (/[A-Z]/.test(password)) score += 1;
  if (/[0-9]/.test(password)) score += 1;
  if (/[^A-Za-z0-9]/.test(password)) score += 1;
  return score;
}

export default function SignUpPage() {
  useDocumentTitle('Create Reader Account');
  const navigate = useNavigate();
  const setUser = useAppStore((s) => s.setUser);
  const setPendingEmail = useAppStore((s) => s.setPendingEmail);
  const setPendingCode = useAppStore((s) => s.setPendingCode);
  const [authError, setAuthError] = useState<string | null>(null);

  const {
    register,
    watch,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignUpFormValues>({
    resolver: zodResolver(signUpSchema),
    defaultValues: { acceptTerms: false },
  });

  const passwordVal = watch('password') || '';
  const strength = getPasswordStrength(passwordVal);

  const onSubmit = async (values: SignUpFormValues) => {
    setAuthError(null);
    try {
      const res = await authService.signUp(values.name, values.email, values.password);
      setUser(res.user);
      setPendingEmail(values.email);
      setPendingCode(res.devCode ?? null);
      navigate('/auth/verify-email');
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Unable to create account');
    }
  };

  return (
    <div className="space-y-5">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Reader Membership</p>
        <h1 className="mt-1 font-serif text-2xl font-semibold text-ink-primary">
          Create your Tech Blog account
        </h1>
        <p className="mt-1 text-xs text-ink-secondary">
          Bookmark essays, follow 10+ engineering disciplines, and track reading progress.
        </p>
      </div>

      {authError && (
        <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3.5 text-xs font-medium text-[#DC2626]">
          {authError}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <Input
          label="Full Name"
          leftIcon={<User className="h-4 w-4" />}
          placeholder="Elena Lin"
          error={errors.name?.message}
          {...register('name')}
        />

        <Input
          label="Email Address"
          type="email"
          leftIcon={<Mail className="h-4 w-4" />}
          placeholder="you@domain.com"
          error={errors.email?.message}
          {...register('email')}
        />

        <div>
          <Input
            label="Password"
            enablePasswordToggle
            leftIcon={<Lock className="h-4 w-4" />}
            placeholder="Min 10 chars, 1 uppercase, 1 number"
            error={errors.password?.message}
            {...register('password')}
          />
          <div className="mt-2 grid grid-cols-4 gap-1.5" aria-hidden="true">
            {[1, 2, 3, 4].map((seg) => (
              <span
                key={seg}
                className={cn(
                  'h-1.5 rounded-full transition-colors',
                  strength >= seg
                    ? strength >= 3
                      ? 'bg-editorial-sageInk'
                      : 'bg-editorial-amberInk'
                    : 'bg-canvas-subtle'
                )}
              />
            ))}
          </div>
        </div>

        <Input
          label="Confirm Password"
          enablePasswordToggle
          leftIcon={<Lock className="h-4 w-4" />}
          placeholder="Re-enter password"
          error={errors.confirmPassword?.message}
          {...register('confirmPassword')}
        />

        <div>
          <label className="flex items-start gap-2 text-xs text-ink-secondary">
            <input
              type="checkbox"
              {...register('acceptTerms')}
              className="mt-0.5 h-4 w-4 rounded border-stone-input text-editorial-blue"
            />
            <span>I agree to the Tech Blog Editorial Terms and Privacy Policy.</span>
          </label>
          {errors.acceptTerms && (
            <p role="alert" className="mt-1 text-xs font-medium text-[#DC2626]">
              {errors.acceptTerms.message}
            </p>
          )}
        </div>

        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Create Account →
        </Button>
      </form>

      <p className="text-center text-xs text-ink-secondary">
        Already have an account?{' '}
        <Link to="/auth/signin" className="font-semibold text-editorial-blue hover:underline">
          Sign in
        </Link>
      </p>
    </div>
  );
}
