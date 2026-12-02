import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Lock } from 'lucide-react';
import { resetPasswordSchema, type ResetPasswordFormValues } from '@/schemas/validation';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';

export default function ResetPasswordPage() {
  useDocumentTitle('Set New Password');
  const navigate = useNavigate();
  const pendingResetToken = useAppStore((s) => s.pendingResetToken);
  const setPendingResetToken = useAppStore((s) => s.setPendingResetToken);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<ResetPasswordFormValues>({
    resolver: zodResolver(resetPasswordSchema),
  });

  const onSubmit = async (values: ResetPasswordFormValues) => {
    setErrorMsg(null);

    if (!pendingResetToken) {
      setErrorMsg('Your reset authorization has expired. Please request a new code.');
      return;
    }

    try {
      await authService.resetPassword(values.password, pendingResetToken);
      setPendingResetToken(null);
      navigate('/auth/reset-success');
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : 'Could not update password');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Credentials Update</p>
        <h1 className="mt-1 font-serif text-2xl font-semibold text-ink-primary">
          Create a new password
        </h1>
        <p className="mt-1 text-xs text-ink-secondary">
          Use at least 10 characters including an uppercase letter and a number.
        </p>
      </div>

      {errorMsg && (
        <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs text-[#DC2626]">
          {errorMsg}
        </div>
      )}

      <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-4">
        <Input
          label="New Password"
          enablePasswordToggle
          leftIcon={<Lock className="h-4 w-4" />}
          error={errors.password?.message}
          {...register('password')}
        />
        <Input
          label="Confirm New Password"
          enablePasswordToggle
          leftIcon={<Lock className="h-4 w-4" />}
          error={errors.confirmPassword?.message}
          {...register('confirmPassword')}
        />
        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Update Password →
        </Button>
      </form>
    </div>
  );
}
