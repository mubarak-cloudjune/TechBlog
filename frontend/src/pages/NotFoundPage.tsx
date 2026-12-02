import { Link } from 'react-router-dom';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';

export default function NotFoundPage() {
  useDocumentTitle('404 Page Not Found');
  return (
    <div className="mx-auto max-w-xl py-10">
      <div className="rounded-3xl border border-stone-border bg-white p-8 text-center shadow-editorial sm:p-12">
        <Badge tone="amber">Error 404 · Page Not Found</Badge>
        <h1 className="mt-4 font-serif text-4xl font-semibold text-ink-primary">
          This dispatch does not exist.
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-secondary">
          The URL you followed may have been archived, renamed, or mistyped. Return to the main publication index or explore our archive.
        </p>
        <div className="mt-7 flex flex-wrap justify-center gap-3">
          <Link to="/">
            <Button>Return Home</Button>
          </Link>
          <Link to="/explore">
            <Button variant="secondary">Explore All Articles</Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
