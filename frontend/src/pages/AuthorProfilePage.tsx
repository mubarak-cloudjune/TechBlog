import { Link, useParams } from 'react-router-dom';
import { ArrowLeft, Check, Globe, Plus, Users } from 'lucide-react';
import { useArticlesQuery, useAuthorBySlugQuery } from '@/hooks/useArticles';
import { useReaderActions } from '@/hooks/useReader';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { ArticleGridSkeleton, ErrorState } from '@/components/ui/StateViews';
import { formatCompactNumber } from '@/utils/formatters';

export default function AuthorProfilePage() {
  const { slug } = useParams<{ slug: string }>();
  const { data: author, isLoading, isError, refetch } = useAuthorBySlugQuery(slug);
  const { data: articlesData, isLoading: loadingArticles } = useArticlesQuery({
    authorId: author?.id,
    pageSize: 12,
  });

  const followedAuthorIds = useAppStore((s) => s.followedAuthorIds);
  const { toggleFollowAuthor } = useReaderActions();

  useDocumentTitle(author ? `${author.name} — Author Profile` : 'Author Profile', author?.bio);

  if (isLoading) return <ArticleGridSkeleton count={3} />;
  if (isError) return <ErrorState onRetry={() => refetch()} />;
  if (!author) {
    return (
      <ErrorState
        title="Author profile not found"
        message="This contributor page could not be located."
      />
    );
  }

  const isFollowing = followedAuthorIds.includes(author.id);

  return (
    <div className="space-y-10">
      <div>
        <Link
          to="/about"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-secondary hover:text-editorial-blue"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Editorial Masthead
        </Link>
      </div>

      <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-10">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div className="flex flex-col gap-5 sm:flex-row sm:items-center">
            <div className="flex h-20 w-20 shrink-0 items-center justify-center rounded-3xl border border-[#BFDBFE] bg-editorial-blueTint font-serif text-2xl font-bold text-editorial-blueDark">
              {author.initials}
            </div>
            <div>
              <Badge tone={author.tone}>{author.affiliation}</Badge>
              <h1 className="mt-2 font-serif text-3xl font-semibold text-ink-primary">
                {author.name}
              </h1>
              <p className="text-sm font-medium text-editorial-blue">{author.role}</p>
              <p className="mt-3 max-w-2xl text-sm leading-relaxed text-ink-secondary">
                {author.bio}
              </p>
            </div>
          </div>

          <div className="flex flex-col items-start gap-3 md:items-end">
            <Button
              variant={isFollowing ? 'subtle' : 'primary'}
              onClick={() => void toggleFollowAuthor(author.id)}
              leftIcon={isFollowing ? <Check className="h-4 w-4" /> : <Plus className="h-4 w-4" />}
            >
              {isFollowing ? 'Following Author' : 'Follow Author'}
            </Button>
            {author.socials.website && (
              <a
                href={author.socials.website}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-ink-muted hover:text-editorial-blue"
              >
                <Globe className="h-3.5 w-3.5" />
                Research Homepage
              </a>
            )}
          </div>
        </div>

        <div className="mt-8 grid grid-cols-3 gap-4 border-t border-stone-border pt-6 sm:max-w-lg">
          <div>
            <p className="font-serif text-2xl font-bold text-ink-primary">{author.articlesCount}</p>
            <p className="text-xs text-ink-muted">Published Essays</p>
          </div>
          <div>
            <p className="font-serif text-2xl font-bold text-ink-primary">{author.totalReads}</p>
            <p className="text-xs text-ink-muted">Total Reads</p>
          </div>
          <div>
            <p className="inline-flex items-center gap-1 font-serif text-2xl font-bold text-ink-primary">
              <Users className="h-4 w-4 text-editorial-blue" />
              {formatCompactNumber(author.followersCount)}
            </p>
            <p className="text-xs text-ink-muted">Followers</p>
          </div>
        </div>
      </section>

      <section>
        <h2 className="mb-6 font-serif text-2xl font-semibold text-ink-primary">
          Published Essays by {author.name}
        </h2>
        {loadingArticles ? (
          <ArticleGridSkeleton count={3} />
        ) : (
          <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
            {(articlesData?.items ?? []).map((article) => (
              <ArticleCard key={article.id} article={article} author={author} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
