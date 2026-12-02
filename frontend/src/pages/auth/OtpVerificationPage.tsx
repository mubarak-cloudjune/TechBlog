import { useEffect, useRef, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { ShieldAlert } from 'lucide-react';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';

export default function OtpVerificationPage() {
  useDocumentTitle('OTP Verification');
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const flow = searchParams.get('flow') || 'signup';

  const pendingEmail = useAppStore((s) => s.pendingEmail);
  const updateUserProfile = useAppStore((s) => s.updateUserProfile);
  const setUser = useAppStore((s) => s.setUser);
  const pendingCode = useAppStore((s) => s.pendingCode);
  const setPendingCode = useAppStore((s) => s.setPendingCode);
  const setPendingResetToken = useAppStore((s) => s.setPendingResetToken);

  const [digits, setDigits] = useState<string[]>(['', '', '', '', '', '']);
  const [error, setError] = useState<string | null>(null);
  const [resentNote, setResentNote] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [secondsLeft, setSecondsLeft] = useState(45);
  const inputRefs = useRef<Array<HTMLInputElement | null>>([]);

  useEffect(() => {
    if (secondsLeft <= 0) return;
    const timer = setInterval(() => setSecondsLeft((s) => s - 1), 1000);
    return () => clearInterval(timer);
  }, [secondsLeft]);

  const handleDigitChange = (index: number, value: string) => {
    const clean = value.replace(/\D/g, '').slice(-1);
    const next = [...digits];
    next[index] = clean;
    setDigits(next);
    setError(null);
    if (clean && index < 5) {
      inputRefs.current[index + 1]?.focus();
    }
  };

  const handleKeyDown = (index: number, e: React.KeyboardEvent<HTMLInputElement>) => {
    if (e.key === 'Backspace' && !digits[index] && index > 0) {
      inputRefs.current[index - 1]?.focus();
    }
  };

  const handlePaste = (e: React.ClipboardEvent) => {
    e.preventDefault();
    const pasted = e.clipboardData.getData('text').replace(/\D/g, '').slice(0, 6);
    if (!pasted) return;
    const next = Array.from({ length: 6 }, (_, i) => pasted[i] || '');
    setDigits(next);
    inputRefs.current[Math.min(5, pasted.length - 1)]?.focus();
  };

  const handleVerify = async (e: React.FormEvent) => {
    e.preventDefault();
    const code = digits.join('');
    if (code.length < 6) {
      setError('Please enter all 6 digits.');
      return;
    }
    setIsSubmitting(true);
    setError(null);
    try {
      if (flow === 'reset') {
        const { resetToken } = await authService.verifyResetOtp(pendingEmail, code);
        setPendingResetToken(resetToken);
        setPendingCode(null);
        navigate('/auth/reset-password');
      } else {
        await authService.verifyEmail(pendingEmail, code);
        // Re-read the profile so `emailVerified` comes from the server.
        const currentUser = await authService.getCurrentUser();
        if (currentUser) {
          setUser(currentUser);
        } else {
          updateUserProfile({ emailVerified: true });
        }
        setPendingCode(null);
        navigate('/auth/verified');
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification failed');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleResend = async () => {
    setSecondsLeft(45);
    setError(null);
    setResentNote(null);

    try {
      const result =
        flow === 'reset'
          ? await authService.requestPasswordReset(pendingEmail)
          : await authService.resendVerification();

      setPendingCode(result.devCode ?? null);
      setResentNote(
        result.devCode
          ? `Development mode: your new code is ${result.devCode}.`
          : 'A new code has been sent. It may take a minute to arrive.'
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not resend the code');
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Two-Step Verification</p>
        <h1 className="mt-1 font-serif text-2xl font-semibold text-ink-primary">
          Enter 6-digit code
        </h1>
        <p className="mt-1 text-xs text-ink-secondary">
          Verifying <strong className="text-ink-primary">{pendingEmail}</strong>.
          {pendingCode ? (
            <>
              {' '}Development mode code: <strong>{pendingCode}</strong>.
            </>
          ) : null}
        </p>
      </div>

      {error && (
        <div role="alert" className="flex items-start gap-2 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs font-medium text-[#DC2626]">
          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {resentNote && (
        <div role="status" className="rounded-xl border border-[#BFDBFE] bg-editorial-blueTint p-3 text-xs text-editorial-blueDark">
          {resentNote}
        </div>
      )}

      <form onSubmit={handleVerify} className="space-y-5">
        <div className="flex justify-between gap-2" onPaste={handlePaste}>
          {digits.map((digit, idx) => (
            <input
              key={idx}
              ref={(el) => {
                inputRefs.current[idx] = el;
              }}
              type="text"
              inputMode="numeric"
              maxLength={1}
              value={digit}
              onChange={(e) => handleDigitChange(idx, e.target.value)}
              onKeyDown={(e) => handleKeyDown(idx, e)}
              aria-label={`Digit ${idx + 1}`}
              className="h-12 w-11 rounded-xl border border-stone-input bg-canvas text-center font-mono text-lg font-bold text-ink-primary focus:border-editorial-blue focus:bg-white focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
            />
          ))}
        </div>

        <Button type="submit" isLoading={isSubmitting} className="w-full">
          Verify Code →
        </Button>
      </form>

      <div className="flex items-center justify-between text-xs text-ink-muted">
        <span>{secondsLeft > 0 ? `Resend available in 0:${String(secondsLeft).padStart(2, '0')}` : 'Didn’t receive a code?'}</span>
        <button
          type="button"
          disabled={secondsLeft > 0}
          onClick={handleResend}
          className="font-semibold text-editorial-blue hover:underline disabled:cursor-not-allowed disabled:opacity-50"
        >
          Resend OTP
        </button>
      </div>
    </div>
  );
}
