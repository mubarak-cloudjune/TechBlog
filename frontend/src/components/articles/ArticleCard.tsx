import { Link } from 'react-router-dom';
import { Bookmark, Clock, Heart } from 'lucide-react';
import type { Article, Author } from '@/types';
import { Badge } from '@/components/ui/Badge';
import { CoverIllustration } from '@/components/ui/CoverIllustration';
import { useReaderActions } from '@/hooks/useReader';
import { useAppStore } from '@/store/useAppStore';
import { cn, formatCompactNumber, formatDate } from '@/utils/formatters';

interface ArticleCardProps {
  article: Article;
  author?: Author;
  reasonTag?: string;
}

export function ArticleCard({ article, author, reasonTag }: ArticleCardProps) {
  const isBookmarked = useAppStore((s) => s.bookmarkedIds.includes(article.id));
  const isLiked = useAppStore((s) => s.likedIds.includes(article.id));
  const { toggleBookmark, toggleLike } = useReaderActions();

  return (
    <article className="group flex flex-col justify-between rounded-2xl border border-stone-border bg-white p-4 shadow-soft transition-all duration-200 hover:-translate-y-0.5 hover:shadow-editorial">
      <div>
        <Link to={`/article/${article.slug}`} className="block focus-visible:outline-none">
          <CoverIllustration
            variant={article.coverIllustration}
            tone={article.tone}
            className="h-44 w-full transition-transform duration-300 group-hover:scale-[1.01]"
          />
        </Link>

        <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
          <Link to={`/categories/${article.category}`}>
            <Badge tone={article.tone}>{reasonTag || article.categoryLabel}</Badge>
          </Link>
          <span className="inline-flex items-center gap-1 text-xs font-medium text-ink-muted">
            <Clock className="h-3.5 w-3.5" aria-hidden="true" />
            {article.readingTimeMinutes} min read
          </span>
        </div>

        <Link
          to={`/article/${article.slug}`}
          className="mt-3 block focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-editorial-blue rounded-lg"
        >
          <h3 className="font-serif text-xl font-semibold leading-snug text-ink-primary transition-colors group-hover:text-editorial-blue">
            {article.title}
          </h3>
        </Link>

        <p className="mt-2 line-clamp-2 text-sm leading-relaxed text-ink-secondary">
          {article.excerpt}
        </p>
      </div>

      <div className="mt-5 flex items-center justify-between border-t border-stone-border/70 pt-3.5">
        {author ? (
          <Link
            to={`/authors/${author.slug}`}
            className="flex items-center gap-2.5 text-left hover:opacity-85"
          >
            <span className="flex h-8 w-8 items-center justify-center rounded-full bg-editorial-blueTint text-xs font-bold text-editorial-blueDark">
              {author.initials}
            </span>
            <div>
              <p className="text-xs font-semibold text-ink-primary">{author.name}</p>
              <p className="text-[11px] text-ink-muted">{formatDate(article.publishedAt)}</p>
            </div>
          </Link>
        ) : (
          <span className="text-xs text-ink-muted">{formatDate(article.publishedAt)}</span>
        )}

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={() => toggleLike(article.id)}
            aria-label={isLiked ? 'Unlike article' : 'Like article'}
            aria-pressed={isLiked}
            className={cn(
              'inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-xs font-semibold transition-colors',
              isLiked
                ? 'bg-editorial-roseTint text-editorial-roseInk'
                : 'text-ink-muted hover:bg-canvas-subtle hover:text-ink-primary'
            )}
          >
            <Heart className={cn('h-3.5 w-3.5', isLiked && 'fill-current')} />
            <span>{formatCompactNumber(article.likesCount)}</span>
          </button>

          <button
            type="button"
            onClick={() => toggleBookmark(article.id)}
            aria-label={isBookmarked ? 'Remove bookmark' : 'Bookmark article'}
            aria-pressed={isBookmarked}
            className={cn(
              'flex h-8 w-8 items-center justify-center rounded-full transition-colors',
              isBookmarked
                ? 'bg-editorial-blueTint text-editorial-blue'
                : 'text-ink-muted hover:bg-canvas-subtle hover:text-ink-primary'
            )}
          >
            <Bookmark className={cn('h-4 w-4', isBookmarked && 'fill-current')} />
          </button>
        </div>
      </div>
    </article>
  );
}
