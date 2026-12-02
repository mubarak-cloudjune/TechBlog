import { useSearchParams } from 'react-router-dom';
import { Search, SlidersHorizontal } from 'lucide-react';
import { CATEGORIES } from '@/constants/categories';
import { useArticlesQuery, useAuthorsQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import type { CategorySlug } from '@/types';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { Button } from '@/components/ui/Button';
import { ArticleGridSkeleton, EmptyState, ErrorState } from '@/components/ui/StateViews';
import { cn } from '@/utils/formatters';

export default function ExplorePage() {
  useDocumentTitle('Explore Articles', 'Browse, filter, and sort all technical articles on Tech Blog.');
  const [searchParams, setSearchParams] = useSearchParams();

  const page = Number(searchParams.get('page') || '1');
  const category = (searchParams.get('category') || 'all') as CategorySlug | 'all';
  const sort = (searchParams.get('sort') || 'latest') as 'latest' | 'popular' | 'most-read';
  const search = searchParams.get('q') || '';

  const { data, isLoading, isError, refetch } = useArticlesQuery({
    page,
    pageSize: 6,
    category,
    sort,
    search,
  });
  const { data: authors = [] } = useAuthorsQuery();
  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));

  const updateParam = (key: string, value: string) => {
    const next = new URLSearchParams(searchParams);
    if (!value || value === 'all' || (key === 'page' && value === '1')) {
      next.delete(key);
    } else {
      next.set(key, value);
    }
    if (key !== 'page') next.delete('page');
    setSearchParams(next);
  };

  return (
    <div className="space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-8">
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Complete Archive</p>
        <h1 className="mt-1 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
          Explore All Articles
        </h1>
        <p className="mt-2 max-w-2xl text-sm text-ink-secondary">
          Filter monographs by engineering discipline, search technical topics, or sort by reader engagement.
        </p>

        <div className="mt-6 flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="relative flex-1 max-w-xl">
            <Search className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-ink-muted" />
            <input
              type="search"
              value={search}
              onChange={(e) => updateParam('q', e.target.value)}
              placeholder="Filter by title, keyword, or tag (e.g. RAG, Python 3.14, CRDT)..."
              aria-label="Filter articles"
              className="h-11 w-full rounded-full border border-stone-input bg-canvas pl-10 pr-4 text-sm text-ink-primary focus:border-editorial-blue focus:bg-white focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-muted mr-1">
              <SlidersHorizontal className="h-3.5 w-3.5" />
              Sort:
            </span>
            {(
              [
                { id: 'latest', label: 'Latest' },
                { id: 'popular', label: 'Popular' },
                { id: 'most-read', label: 'Most Read' },
              ] as const
            ).map((opt) => (
              <button
                key={opt.id}
                type="button"
                onClick={() => updateParam('sort', opt.id)}
                className={cn(
                  'rounded-full px-4 py-1.5 text-xs font-semibold transition-colors',
                  sort === opt.id
                    ? 'bg-ink-primary text-white'
                    : 'bg-canvas-subtle text-ink-secondary hover:text-ink-primary'
                )}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>

        <div className="mt-5 flex flex-wrap gap-2 border-t border-stone-border pt-5">
          <button
            type="button"
            onClick={() => updateParam('category', 'all')}
            className={cn(
              'rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors',
              category === 'all'
                ? 'bg-editorial-blue text-white'
                : 'border border-stone-border bg-canvas text-ink-secondary hover:text-ink-primary'
            )}
          >
            All Disciplines
          </button>
          {CATEGORIES.map((cat) => (
            <button
              key={cat.slug}
              type="button"
              onClick={() => updateParam('category', cat.slug)}
              className={cn(
                'rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors',
                category === cat.slug
                  ? 'bg-editorial-blue text-white'
                  : 'border border-stone-border bg-white text-ink-secondary hover:border-editorial-blue hover:text-ink-primary'
              )}
            >
              {cat.name}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <ArticleGridSkeleton count={6} />
      ) : isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title="No essays match those filters"
          description="Try clearing your search term or switching back to All Disciplines."
          actionLabel="Reset Filters"
          onAction={() => setSearchParams({})}
        />
      ) : (
        <>
          <div className="flex items-center justify-between text-xs font-medium text-ink-muted">
            <span>
              Showing {data.items.length} of {data.total} essays
            </span>
            <span>
              Page {data.page} of {data.totalPages}
            </span>
          </div>

          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((article) => (
              <ArticleCard key={article.id} article={article} author={authorMap[article.authorId]} />
            ))}
          </div>

          {data.totalPages > 1 && (
            <nav aria-label="Pagination" className="flex items-center justify-center gap-2 pt-4">
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page <= 1}
                onClick={() => updateParam('page', String(data.page - 1))}
              >
                ← Previous
              </Button>
              {Array.from({ length: data.totalPages }).map((_, idx) => {
                const p = idx + 1;
                return (
                  <button
                    key={p}
                    type="button"
                    onClick={() => updateParam('page', String(p))}
                    aria-current={p === data.page ? 'page' : undefined}
                    className={cn(
                      'h-9 w-9 rounded-full text-xs font-semibold transition-colors',
                      p === data.page
                        ? 'bg-editorial-blue text-white'
                        : 'border border-stone-border bg-white text-ink-primary hover:bg-canvas-subtle'
                    )}
                  >
                    {p}
                  </button>
                );
              })}
              <Button
                variant="secondary"
                size="sm"
                disabled={data.page >= data.totalPages}
                onClick={() => updateParam('page', String(data.page + 1))}
              >
                Next →
              </Button>
            </nav>
          )}
        </>
      )}
    </div>
  );
}
