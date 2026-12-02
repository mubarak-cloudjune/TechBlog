import { Link } from 'react-router-dom';
import { Flame, TrendingUp } from 'lucide-react';
import { useAuthorsQuery, useTrendingArticlesQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Badge } from '@/components/ui/Badge';
import { ArticleGridSkeleton, ErrorState } from '@/components/ui/StateViews';
import { formatCompactNumber, formatDate } from '@/utils/formatters';

export default function TrendingPage() {
  useDocumentTitle('Trending Articles', 'Most read and fastest-rising technical monographs this week.');
  const { data: trending = [], isLoading, isError, refetch } = useTrendingArticlesQuery();
  const { data: authors = [] } = useAuthorsQuery();
  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));

  return (
    <div className="space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-10">
        <Badge tone="peach">
          <Flame className="h-3.5 w-3.5" />
          Weekly Velocity Leaderboard
        </Badge>
        <h1 className="mt-3 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
          Trending Dispatches
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
          Ranked by sustained reading completion, code-block copies, and peer engineering shares over the past 7 days.
        </p>
      </div>

      {isLoading ? (
        <ArticleGridSkeleton count={6} />
      ) : isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : (
        <div className="space-y-4">
          {trending.map((article, index) => {
            const author = authorMap[article.authorId];
            return (
              <article
                key={article.id}
                className="flex flex-col justify-between gap-4 rounded-2xl border border-stone-border bg-white p-5 shadow-soft transition-all hover:border-editorial-blue sm:flex-row sm:items-center"
              >
                <div className="flex items-start gap-4">
                  <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-editorial-blueTint font-serif text-xl font-bold text-editorial-blue">
                    #{index + 1}
                  </span>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={article.tone}>{article.categoryLabel}</Badge>
                      {article.trendingDelta && (
                        <span className="inline-flex items-center gap-1 text-xs font-semibold text-editorial-sageInk">
                          <TrendingUp className="h-3.5 w-3.5" />
                          {article.trendingDelta} velocity
                        </span>
                      )}
                    </div>
                    <Link to={`/article/${article.slug}`}>
                      <h2 className="mt-2 font-serif text-xl font-semibold text-ink-primary hover:text-editorial-blue">
                        {article.title}
                      </h2>
                    </Link>
                    <p className="mt-1 line-clamp-2 text-sm text-ink-secondary">{article.excerpt}</p>
                    <p className="mt-2 text-xs text-ink-muted">
                      {author ? `${author.name} · ` : ''}
                      {formatDate(article.publishedAt)} · {article.readingTimeMinutes} min read
                    </p>
                  </div>
                </div>

                <div className="flex shrink-0 items-center gap-4 border-t border-stone-border pt-3 sm:border-t-0 sm:pt-0">
                  <div className="text-right">
                    <p className="text-sm font-bold text-ink-primary">
                      {formatCompactNumber(article.viewsCount)}
                    </p>
                    <p className="text-[11px] text-ink-muted">reads</p>
                  </div>
                  <div className="text-right">
                    <p className="text-sm font-bold text-ink-primary">
                      {formatCompactNumber(article.likesCount)}
                    </p>
                    <p className="text-[11px] text-ink-muted">likes</p>
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
