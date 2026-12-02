import { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import { BookMarked, Compass, Flame, Home, Layers, Menu, Search, ShieldCheck, Sparkles, User, X } from 'lucide-react';
import { useAppStore } from '@/store/useAppStore';
import { Button } from '@/components/ui/Button';
import { cn } from '@/utils/formatters';

const NAV_ITEMS = [
  { to: '/', label: 'Home', icon: Home },
  { to: '/explore', label: 'Explore', icon: Compass },
  { to: '/categories', label: 'Categories', icon: Layers },
  { to: '/trending', label: 'Trending', icon: Flame },
  { to: '/recommended', label: 'Recommended', icon: Sparkles },
  { to: '/about', label: 'About', icon: BookMarked },
];

export function MainLayout() {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');
  const navigate = useNavigate();
  const user = useAppStore((s) => s.user);
  const bookmarkedCount = useAppStore((s) => s.bookmarkedIds.length);
  const interactionError = useAppStore((s) => s.interactionError);
  const setInteractionError = useAppStore((s) => s.setInteractionError);

  // Editors and administrators get one extra destination; the backend still
  // enforces the role on every request.
  const navItems =
    user && (user.role === 'editor' || user.role === 'admin')
      ? [...NAV_ITEMS, { to: '/admin', label: 'Admin', icon: ShieldCheck }]
      : NAV_ITEMS;

  const handleQuickSearch = (e: React.FormEvent) => {
    e.preventDefault();
    const trimmed = quickQuery.trim();
    navigate(trimmed ? `/search?q=${encodeURIComponent(trimmed)}` : '/search');
    setMobileMenuOpen(false);
  };

  return (
    <div className="flex min-h-screen flex-col bg-canvas text-ink-primary">
      <header className="sticky top-0 z-40 border-b border-stone-border/80 bg-canvas/90 backdrop-blur-md">
        <div className="mx-auto flex h-16 max-w-7xl items-center justify-between gap-4 px-4 sm:px-6 lg:px-8">
          <Link to="/" className="flex items-center gap-2.5 focus-visible:outline-none">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl border border-[#BFDBFE] bg-editorial-blueTint font-serif text-lg font-bold text-editorial-blue">
              T
            </span>
            <div className="flex items-baseline gap-1.5">
              <span className="font-serif text-xl font-bold tracking-tight text-ink-primary">TechBlog</span>
              <span className="text-[10px] font-bold uppercase tracking-[0.2em] text-editorial-blue">
                AI
              </span>
            </div>
          </Link>

          <nav aria-label="Primary Navigation" className="hidden items-center gap-1 lg:flex">
            {navItems.map(({ to, label }) => (
              <NavLink
                key={to}
                to={to}
                end={to === '/'}
                className={({ isActive }) =>
                  cn(
                    'rounded-full px-3.5 py-1.5 text-sm font-medium transition-colors',
                    isActive
                      ? 'bg-editorial-blueTint font-semibold text-editorial-blueDark'
                      : 'text-ink-secondary hover:bg-canvas-subtle hover:text-ink-primary'
                  )
                }
              >
                {label}
              </NavLink>
            ))}
          </nav>

          <div className="hidden items-center gap-3 md:flex">
            <form onSubmit={handleQuickSearch} className="relative">
              <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-ink-muted" />
              <input
                type="search"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder="Search essays..."
                aria-label="Search articles"
                className="h-9 w-44 rounded-full border border-stone-input bg-white pl-9 pr-3 text-xs text-ink-primary placeholder:text-ink-muted transition-all focus:w-56 focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
              />
            </form>

            {user ? (
              <div className="flex items-center gap-2.5">
                <Link to="/studio">
                  <Button size="sm" variant="primary">
                    Studio
                  </Button>
                </Link>
                <Link
                  to="/dashboard"
                  className="inline-flex items-center gap-2 rounded-full border border-[#BFDBFE] bg-editorial-blueTint px-3 py-1.5 text-xs font-semibold text-editorial-blueDark transition-colors hover:bg-[#DBEAFE]"
                >
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-editorial-blue text-[10px] font-bold text-white">
                    {user.initials}
                  </span>
                  <span>{user.name.split(' ')[0]}</span>
                  <span className="rounded-full bg-white px-1.5 py-0.5 text-[10px] text-editorial-blue">
                    {bookmarkedCount}
                  </span>
                </Link>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  to="/auth/signin"
                  className="px-3 py-1.5 text-sm font-semibold text-ink-secondary hover:text-ink-primary"
                >
                  Sign In
                </Link>
                <Link to="/auth/signup">
                  <Button size="sm">Get Started</Button>
                </Link>
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={() => setMobileMenuOpen((prev) => !prev)}
            aria-expanded={mobileMenuOpen}
            aria-label="Toggle navigation menu"
            className="inline-flex h-10 w-10 items-center justify-center rounded-xl border border-stone-border bg-white text-ink-primary lg:hidden"
          >
            {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
        </div>

        {mobileMenuOpen && (
          <div className="border-t border-stone-border bg-white px-4 py-5 shadow-editorial lg:hidden">
            <form onSubmit={handleQuickSearch} className="mb-4">
              <div className="relative">
                <Search className="pointer-events-none absolute left-3.5 top-3 h-4 w-4 text-ink-muted" />
                <input
                  type="search"
                  value={quickQuery}
                  onChange={(e) => setQuickQuery(e.target.value)}
                  placeholder="Search essays, tags, authors..."
                  className="h-10 w-full rounded-full border border-stone-input bg-canvas pl-10 pr-4 text-sm"
                />
              </div>
            </form>
            <nav className="grid gap-1">
              {navItems.map(({ to, label, icon: Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === '/'}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium',
                      isActive ? 'bg-editorial-blueTint font-semibold text-editorial-blueDark' : 'text-ink-secondary'
                    )
                  }
                >
                  <Icon className="h-4 w-4" />
                  <span>{label}</span>
                </NavLink>
              ))}
              <NavLink
                to="/dashboard"
                onClick={() => setMobileMenuOpen(false)}
                className="flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium text-ink-secondary"
              >
                <User className="h-4 w-4" />
                <span>Reader Dashboard ({bookmarkedCount} saved)</span>
              </NavLink>
            </nav>
            <div className="mt-4 flex gap-2 border-t border-stone-border pt-4">
              <Link to="/auth/signin" onClick={() => setMobileMenuOpen(false)} className="flex-1">
                <Button variant="secondary" className="w-full">
                  Sign In
                </Button>
              </Link>
              <Link to="/onboarding/interests" onClick={() => setMobileMenuOpen(false)} className="flex-1">
                <Button className="w-full">Personalize</Button>
              </Link>
            </div>
          </div>
        )}
      </header>

      {interactionError && (
        <div className="mx-auto w-full max-w-7xl px-4 pt-4 sm:px-6 lg:px-8">
          <div
            role="alert"
            className="flex items-start justify-between gap-3 rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm font-medium text-[#B91C1C]"
          >
            <span>{interactionError}</span>
            <button
              type="button"
              onClick={() => setInteractionError(null)}
              aria-label="Dismiss error"
              className="rounded px-1 text-base leading-none text-[#B91C1C] hover:opacity-70"
            >
              ×
            </button>
          </div>
        </div>
      )}

      <main className="mx-auto w-full max-w-7xl flex-1 px-4 py-8 sm:px-6 lg:px-8">
        <Outlet />
      </main>

      <footer className="mt-16 border-t border-stone-border bg-white">
        <div className="mx-auto max-w-7xl px-4 py-12 sm:px-6 lg:px-8">
          <div className="grid gap-8 md:grid-cols-4">
            <div className="md:col-span-2">
              <Link to="/" className="font-serif text-xl font-bold text-ink-primary">
                Tech Blog
              </Link>
              <p className="mt-2.5 max-w-md text-sm leading-relaxed text-ink-secondary">
                A light-mode technical reading room dedicated to AI systems, distributed consensus,
                and reproducible software engineering.
              </p>
            </div>
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-ink-muted">Publication</h4>
              <ul className="mt-3 space-y-2 text-sm text-ink-secondary">
                <li><Link to="/explore" className="hover:text-editorial-blue">Explore Archive</Link></li>
                <li><Link to="/categories" className="hover:text-editorial-blue">All 10 Disciplines</Link></li>
                <li><Link to="/trending" className="hover:text-editorial-blue">Trending Dispatches</Link></li>
                <li><Link to="/recommended" className="hover:text-editorial-blue">Recommended For You</Link></li>
              </ul>
            </div>
            <div>
              <h4 className="text-xs font-bold uppercase tracking-wider text-ink-muted">Editorial</h4>
              <ul className="mt-3 space-y-2 text-sm text-ink-secondary">
                <li><Link to="/about" className="hover:text-editorial-blue">About & Masthead</Link></li>
                <li><Link to="/contact" className="hover:text-editorial-blue">Contact & Pitch</Link></li>
                <li><Link to="/onboarding/interests" className="hover:text-editorial-blue">Topic Preferences</Link></li>
                <li><Link to="/dashboard" className="hover:text-editorial-blue">Reader Dashboard</Link></li>
              </ul>
            </div>
          </div>
          <div className="mt-10 flex flex-col items-center justify-between gap-3 border-t border-stone-border pt-6 text-xs text-ink-muted sm:flex-row">
            <p>© {new Date().getFullYear()} Tech Blog Publications. All rights reserved.</p>
            <p>Crafted with calm editorial typography and zero dark-pattern clutter.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}
