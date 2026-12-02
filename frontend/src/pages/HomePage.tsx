import { Link } from 'react-router-dom';
import { ArrowRight, Flame, Sparkles } from 'lucide-react';
import { CATEGORIES } from '@/constants/categories';
import { useArticlesQuery, useAuthorsQuery, useRecommendedArticlesQuery, useTrendingArticlesQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { CoverIllustration } from '@/components/ui/CoverIllustration';
import { ArticleGridSkeleton, ErrorState } from '@/components/ui/StateViews';
import { NewsletterBanner } from '@/components/newsletter/NewsletterBanner';
import { formatCompactNumber, formatDate } from '@/utils/formatters';

export default function HomePage() {
  useDocumentTitle('Home', 'Deep-dive engineering essays, AI systems architecture, and reproducible benchmarks.');

  const followedTopics = useAppStore((s) => s.followedTopics);
  const readingHistory = useAppStore((s) => s.readingHistory);

  const { data: latestData, isLoading, isError, refetch } = useArticlesQuery({ page: 1, pageSize: 6, sort: 'latest' });
  const { data: trending = [] } = useTrendingArticlesQuery();
  const { data: authors = [] } = useAuthorsQuery();
  const { data: recommended = [] } = useRecommendedArticlesQuery(
    followedTopics,
    readingHistory.map((h) => h.articleId)
  );

  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));
  const heroArticle = latestData?.items[0];
  const heroAuthor = heroArticle ? authorMap[heroArticle.authorId] : undefined;

  return (
    <div className="space-y-16">
      <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-10">
        <div className="grid items-center gap-8 lg:grid-cols-12">
          <div className="lg:col-span-7">
            <Badge tone="blue">Issue No. 148 • Systems & AI Architecture</Badge>
            <h1 className="mt-4 font-serif text-3xl font-semibold leading-tight text-ink-primary sm:text-5xl">
              {heroArticle
                ? heroArticle.title
                : 'Engineering essays written with clarity and empirical rigor.'}
            </h1>
            <p className="mt-4 max-w-2xl text-base leading-relaxed text-ink-secondary">
              {heroArticle?.subtitle}
            </p>
            <div className="mt-6 flex flex-wrap items-center gap-3">
              {heroArticle && (
                <Link to={`/article/${heroArticle.slug}`}>
                  <Button size="lg" rightIcon={<ArrowRight className="h-4 w-4" />}>
                    Read Lead Monograph ({heroArticle.readingTimeMinutes} min)
                  </Button>
                </Link>
              )}
              <Link to="/onboarding/interests">
                <Button variant="secondary" size="lg">
                  Customize Your Feed
                </Button>
              </Link>
            </div>
            {heroArticle && heroAuthor && (
              <p className="mt-5 text-xs font-medium text-ink-muted">
                By{' '}
                <Link to={`/authors/${heroAuthor.slug}`} className="font-semibold text-ink-primary hover:underline">
                  {heroAuthor.name}
                </Link>{' '}
                · {formatDate(heroArticle.publishedAt)} · {formatCompactNumber(heroArticle.viewsCount)} reads
              </p>
            )}
          </div>

          <div className="lg:col-span-5">
            {heroArticle && (
              <Link to={`/article/${heroArticle.slug}`} className="block">
                <CoverIllustration
                  variant={heroArticle.coverIllustration}
                  tone={heroArticle.tone}
                  className="h-64 w-full sm:h-72"
                />
              </Link>
            )}
          </div>
        </div>
      </section>

      <section aria-labelledby="categories-strip-heading">
        <div className="flex items-center justify-between gap-4">
          <h2 id="categories-strip-heading" className="font-serif text-2xl font-semibold text-ink-primary">
            Explore 10 Engineering Disciplines
          </h2>
          <Link to="/categories" className="text-sm font-semibold text-editorial-blue hover:underline">
            View all categories →
          </Link>
        </div>
        <div className="mt-4 flex flex-wrap gap-2.5">
          {CATEGORIES.map((cat) => (
            <Link
              key={cat.slug}
              to={`/categories/${cat.slug}`}
              className="inline-flex items-center gap-2 rounded-full border border-stone-border bg-white px-4 py-2 text-xs font-semibold text-ink-primary shadow-soft transition-colors hover:border-editorial-blue hover:bg-editorial-blueTint hover:text-editorial-blueDark"
            >
              <span>{cat.name}</span>
              <span className="rounded-full bg-canvas-subtle px-2 py-0.5 text-[10px] text-ink-muted">
                {cat.articleCount}
              </span>
            </Link>
          ))}
        </div>
      </section>

      <section aria-labelledby="latest-heading">
        <div className="mb-6 flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-bold uppercase tracking-wider text-editorial-blue">Fresh From The Desk</p>
            <h2 id="latest-heading" className="mt-1 font-serif text-3xl font-semibold text-ink-primary">
              Latest Technical Essays
            </h2>
          </div>
          <Link to="/explore">
            <Button variant="secondary" size="sm" rightIcon={<ArrowRight className="h-3.5 w-3.5" />}>
              Explore Archive
            </Button>
          </Link>
        </div>

        {isLoading ? (
          <ArticleGridSkeleton count={6} />
        ) : isError ? (
          <ErrorState onRetry={() => refetch()} />
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {latestData?.items.map((article) => (
              <ArticleCard key={article.id} article={article} author={authorMap[article.authorId]} />
            ))}
          </div>
        )}
      </section>

      <section className="rounded-3xl border border-stone-border bg-canvas-subtle p-6 sm:p-10">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-2.5">
            <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-white text-editorial-blue shadow-soft">
              <Flame className="h-5 w-5" />
            </span>
            <div>
              <h2 className="font-serif text-2xl font-semibold text-ink-primary">Trending Across Tech Blog</h2>
              <p className="text-xs text-ink-secondary">Highest reader completion and discussion velocity this week</p>
            </div>
          </div>
          <Link to="/trending" className="text-sm font-semibold text-editorial-blue hover:underline">
            Full Trending Index →
          </Link>
        </div>

        <div className="mt-6 grid gap-4 md:grid-cols-2">
          {trending.slice(0, 4).map((item, idx) => (
            <Link
              key={item.id}
              to={`/article/${item.slug}`}
              className="flex items-start gap-4 rounded-2xl border border-stone-border bg-white p-4 shadow-soft transition-colors hover:border-editorial-blue"
            >
              <span className="font-serif text-2xl font-bold text-editorial-blue">
                0{idx + 1}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex items-center gap-2">
                  <Badge tone={item.tone}>{item.categoryLabel}</Badge>
                  {item.trendingDelta && (
                    <span className="text-xs font-semibold text-editorial-sageInk">{item.trendingDelta}</span>
                  )}
                </div>
                <h3 className="mt-2 font-serif text-lg font-semibold leading-snug text-ink-primary">
                  {item.title}
                </h3>
                <p className="mt-1 text-xs text-ink-muted">
                  {item.readingTimeMinutes} min read · {formatCompactNumber(item.viewsCount)} reads
                </p>
              </div>
            </Link>
          ))}
        </div>
      </section>

      <section aria-labelledby="rec-preview-heading">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-4">
          <div>
            <Badge tone="lavender">
              <Sparkles className="h-3 w-3" />
              Calibrated To {followedTopics.length} Followed Topics
            </Badge>
            <h2 id="rec-preview-heading" className="mt-2 font-serif text-3xl font-semibold text-ink-primary">
              Recommended For You
            </h2>
          </div>
          <Link to="/recommended">
            <Button variant="subtle" size="sm">
              Open Personalized Stream →
            </Button>
          </Link>
        </div>

        <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
          {recommended.slice(0, 3).map((article) => (
            <ArticleCard
              key={article.id}
              article={article}
              author={authorMap[article.authorId]}
              reasonTag={`Matches: ${article.categoryLabel}`}
            />
          ))}
        </div>
      </section>

      <NewsletterBanner />
    </div>
  );
}
