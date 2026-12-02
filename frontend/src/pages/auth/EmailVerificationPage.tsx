import { Link } from 'react-router-dom';
import { MailCheck } from 'lucide-react';
import { useAppStore } from '@/store/useAppStore';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';

export default function EmailVerificationPage() {
  useDocumentTitle('Verify Your Email');
  const pendingEmail = useAppStore((s) => s.pendingEmail);
  const pendingCode = useAppStore((s) => s.pendingCode);

  return (
    <div className="space-y-6 text-center">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-editorial-blueTint text-editorial-blue">
        <MailCheck className="h-7 w-7" />
      </div>

      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink-primary">Check your inbox</h1>
        <p className="mt-2 text-xs leading-relaxed text-ink-secondary">
          We sent a 6-digit code to <strong className="text-ink-primary">{pendingEmail}</strong>.
          Enter it to confirm your address.
          {pendingCode ? (
            <>
              {' '}Development mode code: <strong className="text-ink-primary">{pendingCode}</strong>.
            </>
          ) : null}
        </p>
      </div>

      <Link to="/auth/verify-otp?flow=signup" className="block">
        <Button className="w-full">Enter 6-Digit Verification Code →</Button>
      </Link>

      <p className="text-xs text-ink-muted">
        Entered the wrong address?{' '}
        <Link to="/auth/signup" className="font-semibold text-editorial-blue hover:underline">
          Update email
        </Link>
      </p>
    </div>
  );
}
