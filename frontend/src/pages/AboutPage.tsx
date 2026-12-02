import { Link } from 'react-router-dom';
import { BookOpenCheck, Code2, ShieldCheck } from 'lucide-react';
import { useAuthorsQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { NewsletterBanner } from '@/components/newsletter/NewsletterBanner';

export default function AboutPage() {
  useDocumentTitle('About Us & Editorial Masthead', 'Learn about Tech Blog’s editorial standards, peer-reviewed engineering essays, and contributing editors.');
  const { data: authors = [] } = useAuthorsQuery();

  return (
    <div className="space-y-12">
      <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-12">
        <Badge tone="sage">Editorial Charter</Badge>
        <h1 className="mt-4 max-w-3xl font-serif text-3xl font-semibold leading-tight text-ink-primary sm:text-5xl">
          Calm, rigorous technical journalism for builders of complex software.
        </h1>
        <p className="mt-4 max-w-2xl text-base leading-relaxed text-ink-secondary">
          Tech Blog publishes long-form monographs on artificial intelligence inference,
          distributed consensus, systems security, and modern web architecture. Every essay includes
          verifiable benchmarks, inspectable code listings, and zero sponsored placements.
        </p>

        <div className="mt-8 grid gap-6 md:grid-cols-3">
          {[
            {
              icon: Code2,
              title: 'Reproducible Code',
              desc: 'Every benchmark and algorithm ships with clean, copy-ready reference implementations.',
            },
            {
              icon: BookOpenCheck,
              title: 'Peer-Reviewed Clarity',
              desc: 'Edited by practicing systems engineers to eliminate hype and surface real trade-offs.',
            },
            {
              icon: ShieldCheck,
              title: 'Reader-First Ergonomics',
              desc: 'Warm light-mode typography, generous margins, and zero intrusive popups or trackers.',
            },
          ].map(({ icon: Icon, title, desc }) => (
            <div key={title} className="rounded-2xl border border-stone-border bg-canvas p-5">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-editorial-blueTint text-editorial-blue">
                <Icon className="h-5 w-5" />
              </div>
              <h2 className="mt-4 font-serif text-lg font-semibold text-ink-primary">{title}</h2>
              <p className="mt-1.5 text-xs leading-relaxed text-ink-secondary">{desc}</p>
            </div>
          ))}
        </div>
      </section>

      <section>
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Contributing Editors</p>
            <h2 className="mt-1 font-serif text-3xl font-semibold text-ink-primary">Editorial Masthead</h2>
          </div>
          <Link to="/contact">
            <Button variant="secondary" size="sm">
              Pitch an Essay →
            </Button>
          </Link>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {authors.map((author) => (
            <Link
              key={author.id}
              to={`/authors/${author.slug}`}
              className="rounded-2xl border border-stone-border bg-white p-6 shadow-soft transition-all hover:-translate-y-0.5 hover:border-editorial-blue"
            >
              <div className="flex items-center gap-3.5">
                <span className="flex h-12 w-12 items-center justify-center rounded-2xl bg-editorial-blueTint font-serif text-base font-bold text-editorial-blueDark">
                  {author.initials}
                </span>
                <div>
                  <h3 className="font-serif text-lg font-semibold text-ink-primary">{author.name}</h3>
                  <p className="text-xs font-medium text-editorial-blue">{author.role}</p>
                </div>
              </div>
              <p className="mt-4 line-clamp-3 text-xs leading-relaxed text-ink-secondary">
                {author.bio}
              </p>
              <p className="mt-4 border-t border-stone-border pt-3 text-[11px] font-semibold text-ink-muted">
                {author.articlesCount} Essays · {author.totalReads} Reads
              </p>
            </Link>
          ))}
        </div>
      </section>

      <NewsletterBanner />
    </div>
  );
}
