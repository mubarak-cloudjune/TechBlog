import { useSearchParams } from 'react-router-dom';
import { Search } from 'lucide-react';
import { useArticlesQuery, useAuthorsQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { ArticleGridSkeleton, EmptyState, ErrorState } from '@/components/ui/StateViews';

const SUGGESTED_QUERIES = [
  'Speculative Decoding',
  'Hybrid RAG',
  'Python 3.14',
  'CRDTs',
  'WebAssembly',
  'eBPF',
];

export default function SearchResultsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const query = searchParams.get('q') || '';
  useDocumentTitle(query ? `Search: ${query}` : 'Search Articles');

  const { data, isLoading, isError, refetch } = useArticlesQuery({
    search: query,
    pageSize: 12,
  });
  const { data: authors = [] } = useAuthorsQuery();
  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));

  const updateQuery = (val: string) => {
    const next = new URLSearchParams(searchParams);
    if (val.trim()) next.set('q', val);
    else next.delete('q');
    setSearchParams(next);
  };

  return (
    <div className="space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-8">
        <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Search Index</p>
        <h1 className="mt-1 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
          {query ? `Results for “${query}”` : 'Search Tech Blog'}
        </h1>

        <div className="relative mt-5 max-w-2xl">
          <Search className="pointer-events-none absolute left-4 top-3.5 h-4 w-4 text-ink-muted" />
          <input
            type="search"
            value={query}
            onChange={(e) => updateQuery(e.target.value)}
            placeholder="Type keywords, tags, or architectures..."
            aria-label="Search articles"
            className="h-12 w-full rounded-full border border-stone-input bg-canvas pl-11 pr-4 text-sm text-ink-primary focus:border-editorial-blue focus:bg-white focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
          />
        </div>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-ink-muted">Popular queries:</span>
          {SUGGESTED_QUERIES.map((tag) => (
            <button
              key={tag}
              type="button"
              onClick={() => updateQuery(tag)}
              className="rounded-full bg-canvas-subtle px-3 py-1 text-xs font-semibold text-ink-secondary hover:bg-editorial-blueTint hover:text-editorial-blueDark"
            >
              {tag}
            </button>
          ))}
        </div>
      </div>

      {isLoading ? (
        <ArticleGridSkeleton count={3} />
      ) : isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : !data || data.items.length === 0 ? (
        <EmptyState
          title={`No matching articles for “${query}”`}
          description="Try searching for broader architectural terms like Inference, Retrieval, Python, or Consensus."
          actionLabel="Clear Search"
          onAction={() => updateQuery('')}
        />
      ) : (
        <div className="space-y-4">
          <p className="text-xs font-medium text-ink-muted">
            Found {data.total} {data.total === 1 ? 'essay' : 'essays'}
          </p>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((article) => (
              <ArticleCard key={article.id} article={article} author={authorMap[article.authorId]} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
