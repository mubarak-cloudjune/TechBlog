import { Link, useParams } from 'react-router-dom';
import { Check, Plus } from 'lucide-react';
import { CATEGORIES, TONE_STYLES } from '@/constants/categories';
import { useArticlesQuery, useAuthorsQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import type { CategorySlug } from '@/types';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { ArticleGridSkeleton, EmptyState } from '@/components/ui/StateViews';
import { cn } from '@/utils/formatters';

export default function CategoriesPage() {
  const { slug } = useParams<{ slug?: string }>();
  const activeCategory = CATEGORIES.find((c) => c.slug === slug);

  useDocumentTitle(
    activeCategory ? `${activeCategory.name} Articles` : 'All 10 Engineering Categories',
    activeCategory?.description || 'Browse Tech Blog across 10 specialized engineering disciplines.'
  );

  const followedTopics = useAppStore((s) => s.followedTopics);
  const toggleTopic = useAppStore((s) => s.toggleTopic);

  const { data, isLoading } = useArticlesQuery({
    category: (activeCategory?.slug ?? 'all') as CategorySlug | 'all',
    pageSize: 9,
  });
  const { data: authors = [] } = useAuthorsQuery();
  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));

  return (
    <div className="space-y-10">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-10">
        <Badge tone={activeCategory?.tone ?? 'blue'}>
          {activeCategory ? `${activeCategory.articleCount} Essays` : '10 Core Disciplines'}
        </Badge>
        <div className="mt-3 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
              {activeCategory ? activeCategory.name : 'Engineering Categories'}
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
              {activeCategory
                ? activeCategory.description
                : 'Select any discipline below to filter monographs and customize your followed topics.'}
            </p>
          </div>
          {activeCategory && (
            <Button
              variant={followedTopics.includes(activeCategory.slug) ? 'subtle' : 'primary'}
              onClick={() => toggleTopic(activeCategory.slug)}
              leftIcon={
                followedTopics.includes(activeCategory.slug) ? (
                  <Check className="h-4 w-4" />
                ) : (
                  <Plus className="h-4 w-4" />
                )
              }
            >
              {followedTopics.includes(activeCategory.slug) ? 'Following Topic' : 'Follow Topic'}
            </Button>
          )}
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
        {CATEGORIES.map((cat) => {
          const isSelected = cat.slug === activeCategory?.slug;
          const isFollowed = followedTopics.includes(cat.slug);
          const tone = TONE_STYLES[cat.tone];

          return (
            <div
              key={cat.slug}
              className={cn(
                'flex flex-col justify-between rounded-2xl border bg-white p-4 shadow-soft transition-all',
                isSelected ? 'border-editorial-blue ring-2 ring-editorial-blueTint' : 'border-stone-border'
              )}
            >
              <Link to={`/categories/${cat.slug}`} className="block">
                <span className={cn('inline-block rounded-lg px-2.5 py-1 text-[10px] font-bold uppercase', tone.badgeBg, tone.badgeText)}>
                  {cat.articleCount} Essays
                </span>
                <h2 className="mt-2.5 font-serif text-lg font-semibold text-ink-primary hover:text-editorial-blue">
                  {cat.name}
                </h2>
                <p className="mt-1 line-clamp-2 text-xs leading-relaxed text-ink-secondary">
                  {cat.description}
                </p>
              </Link>
              <button
                type="button"
                onClick={() => toggleTopic(cat.slug)}
                className={cn(
                  'mt-4 inline-flex w-full items-center justify-center gap-1 rounded-full py-1.5 text-xs font-semibold transition-colors',
                  isFollowed
                    ? 'bg-editorial-blueTint text-editorial-blueDark'
                    : 'bg-canvas-subtle text-ink-secondary hover:text-ink-primary'
                )}
              >
                {isFollowed ? '✓ Following' : '+ Follow'}
              </button>
            </div>
          );
        })}
      </div>

      <section>
        <div className="mb-6 flex items-center justify-between">
          <h2 className="font-serif text-2xl font-semibold text-ink-primary">
            {activeCategory ? `Latest in ${activeCategory.name}` : 'All Categorized Essays'}
          </h2>
          {activeCategory && (
            <Link to="/categories" className="text-sm font-semibold text-editorial-blue hover:underline">
              Show all 10 categories
            </Link>
          )}
        </div>

        {isLoading ? (
          <ArticleGridSkeleton count={6} />
        ) : !data || data.items.length === 0 ? (
          <EmptyState
            title="No essays in this category yet"
            description="Explore other disciplines or return to the full archive."
            actionLabel="Browse All Articles"
            actionTo="/explore"
          />
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {data.items.map((article) => (
              <ArticleCard key={article.id} article={article} author={authorMap[article.authorId]} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
