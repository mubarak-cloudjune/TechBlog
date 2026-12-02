import { Link } from 'react-router-dom';
import { RefreshCw } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';

export default function ServerErrorPage() {
  useDocumentTitle('500 Server Error');
  return (
    <div className="mx-auto max-w-xl py-10">
      <div className="rounded-3xl border border-[#FECACA] bg-white p-8 text-center shadow-editorial sm:p-12">
        <Badge tone="rose">Error 500 · Service Interruption</Badge>
        <h1 className="mt-4 font-serif text-4xl font-semibold text-ink-primary">
          Temporary editorial service fault.
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-secondary">
          An upstream API or rendering worker encountered an unexpected condition. You can retry the request or return to the homepage.
        </p>
        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Button onClick={() => window.location.reload()} leftIcon={<RefreshCw className="h-4 w-4" />}>
            Reload Page
          </Button>
          <Link to="/">
            <Button variant="secondary">Back to Home</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
