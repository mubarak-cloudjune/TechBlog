import { useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { ArrowLeft, Bookmark, Check, Clock, Heart, Share2 } from 'lucide-react';
import { useArticleBySlugQuery, useAuthorsQuery } from '@/hooks/useArticles';
import {
  useLikeStatusQuery,
  useReaderActions,
  useReadingProgress,
} from '@/hooks/useReader';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { CoverIllustration } from '@/components/ui/CoverIllustration';
import { CodeBlock } from '@/components/articles/CodeBlock';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { ArticleAiAssistant } from '@/components/articles/ArticleAiAssistant';
import { ErrorState } from '@/components/ui/StateViews';
import { cn, formatCompactNumber, formatDate } from '@/utils/formatters';
import { articleService } from '@/services/articleService';

export default function ArticleDetailsPage() {
  const { slug } = useParams<{ slug: string }>();
  const { data: article, isLoading, isError, refetch } = useArticleBySlugQuery(slug);
  const { data: authors = [] } = useAuthorsQuery();
  const { data: related = [] } = useQuery({
    queryKey: ['articles', 'related', slug],
    queryFn: () => articleService.getRelatedArticles(slug ?? ''),
    enabled: Boolean(slug),
  });

  const [scrollProgress, setScrollProgress] = useState(12);
  const [sharedCopied, setSharedCopied] = useState(false);

  const isBookmarked = useAppStore((s) => (article ? s.bookmarkedIds.includes(article.id) : false));
  const isLiked = useAppStore((s) => (article ? s.likedIds.includes(article.id) : false));
  const { toggleBookmark, toggleLike } = useReaderActions();
  const { data: likeStatus } = useLikeStatusQuery(article?.id);
  const reportProgress = useReadingProgress(article?.id);

  // The like-status endpoint is authoritative for this article's total; the
  // article payload is the fallback for a cold cache.
  const likesCount = likeStatus?.likesCount ?? article?.likesCount ?? 0;

  useDocumentTitle(article?.title || 'Article', article?.excerpt);

  const articleId = article?.id;
  useEffect(() => {
    if (!articleId) return;
    reportProgress(20);

    const onScroll = () => {
      const docHeight = document.documentElement.scrollHeight - window.innerHeight;
      if (docHeight <= 0) return;
      const pct = Math.min(100, Math.max(10, Math.round((window.scrollY / docHeight) * 100)));
      setScrollProgress(pct);
      if (pct > 30) {
        reportProgress(pct);
      }
    };

    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, [articleId, reportProgress]);

  if (isLoading) {
    return (
      <div className="mx-auto max-w-4xl space-y-6 rounded-3xl border border-stone-border bg-white p-8">
        <div className="h-6 w-36 animate-pulse rounded-full bg-canvas-subtle" />
        <div className="h-12 w-5/6 animate-pulse rounded-xl bg-canvas-subtle" />
        <div className="h-72 w-full animate-pulse rounded-2xl bg-canvas-subtle" />
      </div>
    );
  }

  if (isError) return <ErrorState onRetry={() => refetch()} />;

  if (!article) {
    return (
      <ErrorState
        title="Article not found"
        message="The monograph you requested may have moved or does not exist."
      />
    );
  }

  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));
  const author = authorMap[article.authorId];
  const handleShare = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setSharedCopied(true);
      setTimeout(() => setSharedCopied(false), 2000);
    } catch {
      setSharedCopied(false);
    }
  };

  return (
    <>
      <div
        aria-hidden="true"
        className="fixed left-0 top-0 z-50 h-1 bg-editorial-blue transition-all duration-150"
        style={{ width: `${scrollProgress}%` }}
      />

      <div className="space-y-14">
        <div>
          <Link
            to="/explore"
            className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-secondary hover:text-editorial-blue"
          >
            <ArrowLeft className="h-4 w-4" />
            Back to All Articles
          </Link>
        </div>

        <article className="grid gap-10 lg:grid-cols-12">
          <aside className="hidden lg:col-span-3 lg:block">
            <div className="sticky top-24 space-y-6 rounded-2xl border border-stone-border bg-white p-5 shadow-soft">
              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-ink-muted">
                  Reading Progress · {scrollProgress}%
                </p>
                <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-canvas-subtle">
                  <div
                    className="h-full rounded-full bg-editorial-blue transition-all"
                    style={{ width: `${scrollProgress}%` }}
                  />
                </div>
              </div>

              <div>
                <p className="text-[11px] font-bold uppercase tracking-wider text-ink-muted">
                  In This Essay
                </p>
                <ul className="mt-3 space-y-2 text-xs font-medium text-ink-secondary">
                  {article.sections.map((sec) => (
                    <li key={sec.id}>
                      <a href={`#${sec.id}`} className="block hover:text-editorial-blue">
                        {sec.heading}
                      </a>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="flex flex-col gap-2 border-t border-stone-border pt-4">
                <Button
                  variant={isBookmarked ? 'subtle' : 'secondary'}
                  size="sm"
                  onClick={() => toggleBookmark(article.id)}
                  leftIcon={<Bookmark className={cn('h-3.5 w-3.5', isBookmarked && 'fill-current')} />}
                >
                  {isBookmarked ? 'Bookmarked' : 'Save Bookmark'}
                </Button>
                <Button
                  variant={isLiked ? 'subtle' : 'secondary'}
                  size="sm"
                  onClick={() => toggleLike(article.id)}
                  leftIcon={<Heart className={cn('h-3.5 w-3.5', isLiked && 'fill-current')} />}
                >
                  {isLiked ? 'Liked' : 'Like'} ({formatCompactNumber(likesCount)})
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={handleShare}
                  leftIcon={sharedCopied ? <Check className="h-3.5 w-3.5" /> : <Share2 className="h-3.5 w-3.5" />}
                >
                  {sharedCopied ? 'Link Copied' : 'Share Essay'}
                </Button>
              </div>
            </div>
          </aside>

          <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-10 lg:col-span-9">
            <div className="flex flex-wrap items-center gap-3">
              <Link to={`/categories/${article.category}`}>
                <Badge tone={article.tone}>{article.categoryLabel}</Badge>
              </Link>
              <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted">
                <Clock className="h-3.5 w-3.5" />
                {article.readingTimeMinutes} min read
              </span>
              <span className="text-xs text-ink-muted">· Published {formatDate(article.publishedAt)}</span>
            </div>

            <h1 className="mt-4 font-serif text-3xl font-semibold leading-tight text-ink-primary sm:text-4xl">
              {article.title}
            </h1>
            <p className="mt-4 text-lg leading-relaxed text-ink-secondary">{article.subtitle}</p>

            <div className="mt-6 flex flex-wrap items-center justify-between gap-4 border-y border-stone-border py-4">
              {author && (
                <Link to={`/authors/${author.slug}`} className="flex items-center gap-3">
                  <span className="flex h-11 w-11 items-center justify-center rounded-full bg-editorial-blueTint font-serif text-sm font-bold text-editorial-blueDark">
                    {author.initials}
                  </span>
                  <div>
                    <p className="text-sm font-bold text-ink-primary">{author.name}</p>
                    <p className="text-xs text-ink-muted">{author.role}</p>
                  </div>
                </Link>
              )}

              <div className="flex items-center gap-2 lg:hidden">
                <Button
                  variant={isBookmarked ? 'subtle' : 'secondary'}
                  size="sm"
                  onClick={() => toggleBookmark(article.id)}
                >
                  {isBookmarked ? 'Saved' : 'Save'}
                </Button>
                <Button
                  variant={isLiked ? 'subtle' : 'secondary'}
                  size="sm"
                  onClick={() => toggleLike(article.id)}
                >
                  ♥ {formatCompactNumber(likesCount)}
                </Button>
              </div>
            </div>

            <CoverIllustration
              variant={article.coverIllustration}
              tone={article.tone}
              className="my-8 h-64 w-full sm:h-80"
            />

            <div className="space-y-8 text-base leading-[1.8] text-ink-primary">
              {article.sections.map((section) => (
                <section key={section.id} id={section.id} className="scroll-mt-24 space-y-4">
                  <h2 className="font-serif text-2xl font-semibold text-ink-primary">
                    {section.heading}
                  </h2>
                  {section.paragraphs.map((p, idx) => (
                    <p key={idx} className="text-ink-secondary">
                      {p}
                    </p>
                  ))}
                  {section.callout && (
                    <blockquote className="rounded-2xl border-l-4 border-editorial-blue bg-editorial-blueTint/60 p-5 text-sm font-medium leading-relaxed text-ink-primary">
                      {section.callout}
                    </blockquote>
                  )}
                  {section.codeBlock && (
                    <CodeBlock
                      filename={section.codeBlock.filename}
                      language={section.codeBlock.language}
                      code={section.codeBlock.code}
                    />
                  )}
                </section>
              ))}
            </div>

            <div className="mt-10 flex flex-wrap gap-2 border-t border-stone-border pt-6">
              {article.tags.map((tag) => (
                <Link
                  key={tag}
                  to={`/search?q=${encodeURIComponent(tag)}`}
                  className="rounded-full bg-canvas-subtle px-3.5 py-1.5 text-xs font-semibold text-ink-secondary hover:text-editorial-blue"
                >
                  #{tag}
                </Link>
              ))}
            </div>
          </div>
        </article>

        <ArticleAiAssistant slug={article.slug} />

        <section>
          <h2 className="mb-6 font-serif text-2xl font-semibold text-ink-primary">
            Continue Reading
          </h2>
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {related.map(({ article: item, reasons }) => (
              <ArticleCard
                key={item.id}
                article={item}
                author={authorMap[item.authorId]}
                reasonTag={reasons[0]}
              />
            ))}
          </div>
        </section>
      </div>
    </>
  );
}
