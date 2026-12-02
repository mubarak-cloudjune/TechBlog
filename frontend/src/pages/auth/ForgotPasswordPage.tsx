import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Mail } from 'lucide-react';
import { forgotPasswordSchema, type ForgotPasswordFormValues } from '@/schemas/validation';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';

export default function ForgotPasswordPage() {
  useDocumentTitle('Forgot Password');
  const navigate = useNavigate();
  const setPendingEmail = useAppStore((s) => s.setPendingEmail);
  const setPendingCode = useAppStore((s) => s.setPendingCode);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ForgotPasswordFormValues>({
    resolver: zodResolver(forgotPasswordSchema),
  });

  const onSubmit = async (values: ForgotPasswordFormValues) => {
    setErrorMsg(null);
    try {
      const result = await authService.requestPasswordReset(values.email);
      setPendingEmail(values.email);
      setPendingCode(result.devCode ?? null);
      navigate('/auth/verify-otp?flow=reset');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Unable to process request');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Account Recovery</p>
        <h1 className="mt-1 font-serif text-2xl font-semibold text-ink-primary">
          Reset your password
        </h1>
        <p className="mt-1 text-xs leading-relaxed text-ink-secondary">
          Enter the email associated with your Tech Blog account and we will prepare a 6-digit verification code.
        </p>
      </div>

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#DC2626]">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <Input
          label="Email Address"
          type="email"
          leftIcon={<Mail className="h-4 w-4" />}
          placeholder="you@domain.com"
          error={errors.email?.message}
          {...register('email')}
        />
        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Send 6-Digit Reset Code →
        </Button>
      </form>

      <p className="text-center text-xs text-ink-secondary">
        Remembered your password?{' '}
        <Link to="/auth/signin" className="font-semibold text-editorial-blue hover:underline">
          Return to Sign In
        </Link>
      </p>
    </div>
  );
}
