import { Link } from 'react-router-dom';
import { CheckCircle2 } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Button } from '@/components/ui/Button';

export default function AccountVerifiedSuccessPage() {
  useDocumentTitle('Account Verified');
  return (
    <div className="space-y-6 text-center">
      <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-editorial-sageTint text-editorial-sageInk">
        <CheckCircle2 className="h-7 w-7" />
      </div>
      <div>
        <h1 className="font-serif text-2xl font-semibold text-ink-primary">Email verified</h1>
        <p className="mt-2 text-xs leading-relaxed text-ink-secondary">
          Your membership is active. Next, select your engineering interests to calibrate your reading feed.
        </p>
      </div>
      <Link to="/onboarding/interests" className="block">
        <Button className="w-full">Personalize Topics →</Button>
      </Link>
    </div>
  );
}
