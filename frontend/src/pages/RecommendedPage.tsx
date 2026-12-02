import { Link } from 'react-router-dom';
import { RefreshCw, Sliders, Sparkles } from 'lucide-react';
import { ONBOARDING_TOPICS } from '@/constants/categories';
import { useAuthorsQuery, useRecommendedArticlesQuery } from '@/hooks/useArticles';
import { useReaderActions } from '@/hooks/useReader';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { ArticleGridSkeleton, ErrorState } from '@/components/ui/StateViews';
import { cn } from '@/utils/formatters';

export default function RecommendedPage() {
  useDocumentTitle('Recommended For You', 'Personalized engineering reading stream calibrated to your followed topics and reading history.');
  const followedTopics = useAppStore((s) => s.followedTopics);
  const { toggleTopic } = useReaderActions();

  const {
    data: feed,
    isLoading,
    isFetching,
    isError,
    refetch,
  } = useRecommendedArticlesQuery();
  const recommended = feed?.items ?? [];
  const { data: authors = [] } = useAuthorsQuery();
  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));

  return (
    <div className="space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-10">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <Badge tone="lavender">
              <Sparkles className="h-3.5 w-3.5" />
              Personalized Reading Stream
            </Badge>
            <h1 className="mt-3 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
              Recommended For You
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
              {feed?.personalized ? (
                <>
                  Ranked from your {feed.signals.followedTopics} followed topics,{' '}
                  {feed.signals.followedAuthors} authors, {feed.signals.likedArticles} likes and{' '}
                  {feed.signals.readArticles} reads.
                </>
              ) : (
                <>
                  A popularity and freshness fallback. Follow a few topics or authors to make this
                  feed personal.
                </>
              )}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Button
              variant="secondary"
              size="sm"
              isLoading={isFetching}
              onClick={() => refetch()}
              leftIcon={<RefreshCw className="h-3.5 w-3.5" />}
            >
              Refresh Feed
            </Button>
            <Link to="/onboarding/interests">
              <Button variant="subtle" size="sm" leftIcon={<Sliders className="h-3.5 w-3.5" />}>
                Edit Interests
              </Button>
            </Link>
          </div>
        </div>

        <div className="mt-6 border-t border-stone-border pt-5">
          <p className="mb-3 text-xs font-bold uppercase tracking-wider text-ink-muted">
            Toggle Followed Topics
          </p>
          <div className="flex flex-wrap gap-2">
            {ONBOARDING_TOPICS.map((topic) => {
              const active = followedTopics.includes(topic.id);
              return (
                <button
                  key={topic.id}
                  type="button"
                  onClick={() => void toggleTopic(topic.id)}
                  className={cn(
                    'rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors',
                    active
                      ? 'bg-editorial-blue text-white'
                      : 'border border-stone-border bg-canvas text-ink-secondary hover:text-ink-primary'
                  )}
                >
                  {active ? `✓ ${topic.label}` : `+ ${topic.label}`}
                </button>
              );
            })}
          </div>
        </div>
      </div>

      {isLoading ? (
        <ArticleGridSkeleton count={6} />
      ) : isError ? (
        <ErrorState onRetry={() => refetch()} />
      ) : (
        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {recommended.map(({ article, reasons }) => (
            <ArticleCard
              key={article.id}
              article={article}
              author={authorMap[article.authorId]}
              reasonTag={reasons[0] ?? `Curated • ${article.categoryLabel}`}
            />
          ))}
        </div>
      )}
    </div>
  );
}
