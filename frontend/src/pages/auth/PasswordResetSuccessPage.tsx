import { Link } from 'react-router-dom';
import { CheckCircle2 } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';

export default function PasswordResetSuccessPage() {
  useDocumentTitle('Password Reset Complete');
  return (
    <div className="space-y-6 text-center">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-editorial-sageTint text-editorial-sageInk">
        <CheckCircle2 className="h-7 w-7" />
      </div>
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink-primary">Password updated</h1>
        <p className="mt-2 text-xs leading-relaxed text-ink-secondary">
          Your credentials have been updated. You can now sign in to your Tech Blog reading room.
        </p>
      </div>
      <Link to="/auth/signin" className="block">
        <Button className="w-full">Continue to Sign In →</Button>
      </Link>
    </div>
  );
}
