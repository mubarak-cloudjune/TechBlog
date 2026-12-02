import { Link, Outlet } from 'react-router-dom';
import { ArrowLeft, ShieldCheck } from 'lucide-react';

export function AuthLayout() {
  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink-primary">
      <header className="mx-auto flex w-full max-w-6xl items-center justify-between px-4 py-6 sm:px-6">
        <Link to="/" className="flex items-center gap-2.5">
          <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#BFDBFE] bg-editorial-blueTint font-serif text-lg font-bold text-editorial-blue">
            A
          </span>
          <span className="font-serif text-xl font-bold text-ink-primary">Tech Blog</span>
        </Link>
        <Link
          to="/"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-secondary hover:text-ink-primary"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Publication
        </Link>
      </header>

      <main className="mx-auto flex w-full max-w-md flex-1 flex-col justify-center px-4 py-8">
        <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-8">
          <Outlet />
        </div>
        <p className="mt-5 flex items-center justify-center gap-1.5 text-center text-xs text-ink-muted">
          <ShieldCheck className="h-4 w-4 text-editorial-sageInk" />
          Secure session authentication — tokens stay in HttpOnly cookies, protected by CSRF checks.
        </p>
      </main>
    </div>
  );
}
