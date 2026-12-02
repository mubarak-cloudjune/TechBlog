import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Lock, Mail } from 'lucide-react';
import { signInSchema, type SignInFormValues } from '@/schemas/validation';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';

export default function SignInPage() {
  useDocumentTitle('Sign In');
  const navigate = useNavigate();
  const setUser = useAppStore((s) => s.setUser);
  const [authError, setAuthError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<SignInFormValues>({
    resolver: zodResolver(signInSchema),
    defaultValues: { email: 'reader@aetherjournal.dev', password: '', rememberMe: true },
  });

  const onSubmit = async (values: SignInFormValues) => {
    setAuthError(null);
    try {
      const res = await authService.signIn(values.email, values.password);
      setUser(res.user);
      navigate('/dashboard');
    } catch (err) {
      setAuthError(err instanceof Error ? err.message : 'Unable to sign in');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Welcome Back</p>
        <h1 className="mt-1 font-serif text-2xl font-semibold text-ink-primary">
          Sign in to Tech Blog
        </h1>
        <p className="mt-1 text-xs text-ink-secondary">
          Access your saved bookmarks, reading progress, and personalized stream.
        </p>
      </div>

      {authError && (
        <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3.5 text-xs font-medium text-[#DC2626]">
          {authError}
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

        <Input
          label="Password"
          enablePasswordToggle
          leftIcon={<Lock className="h-4 w-4" />}
          placeholder="Enter your password"
          error={errors.password?.message}
          rightLabel={
            <Link to="/auth/forgot-password" className="text-xs font-semibold text-editorial-blue hover:underline">
              Forgot password?
            </Link>
          }
          {...register('password')}
        />

        <label className="flex items-center gap-2 text-xs text-ink-secondary">
          <input
            type="checkbox"
            {...register('rememberMe')}
            className="h-4 w-4 rounded border-stone-input text-editorial-blue"
          />
          Keep me signed in on this browser
        </label>

        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Sign In →
        </Button>
      </form>

      <p className="text-center text-xs text-ink-secondary">
        New to Tech Blog?{' '}
        <Link to="/auth/signup" className="font-semibold text-editorial-blue hover:underline">
          Create a reader account
        </Link>
      </p>
    </div>
  );
}
