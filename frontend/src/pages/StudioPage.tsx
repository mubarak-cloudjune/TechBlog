import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { FileText, PenSquare, Send, Sparkles, Trash2 } from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { articleService } from '@/services/articleService';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/StateViews';
import { cn, formatDate } from '@/utils/formatters';

const STATUS_FILTERS = [
  { value: '', label: 'All' },
  { value: 'draft', label: 'Drafts' },
  { value: 'in_review', label: 'In Review' },
  { value: 'published', label: 'Published' },
  { value: 'archived', label: 'Archived' },
] as const;

const STATUS_TONE = {
  draft: 'amber',
  in_review: 'lavender',
  published: 'sage',
  archived: 'rose',
} as const;

export default function StudioPage() {
  useDocumentTitle('Authoring Studio', 'Draft, review and publish your TechBlog articles.');

  const user = useAppStore((s) => s.user);
  const authStatus = useAppStore((s) => s.authStatus);
  const setUser = useAppStore((s) => s.setUser);
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<string>('');
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const { data: profile, isLoading: loadingProfile } = useQuery({
    queryKey: ['studio', 'profile'],
    queryFn: () => articleService.getStudioProfile(),
    enabled: Boolean(user),
  });

  const { data: page, isLoading: loadingArticles } = useQuery({
    queryKey: ['studio', 'articles', status],
    queryFn: () => articleService.getStudioArticles({ status: status || undefined }),
    enabled: Boolean(user && profile?.canWrite),
  });

  if (authStatus === 'loading' || (user && loadingProfile)) {
    return (
      <div className="mx-auto max-w-4xl rounded-3xl border border-stone-border bg-white p-8 shadow-soft">
        <p className="text-sm text-ink-secondary">Loading your studio...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-stone-border bg-white p-8 text-center shadow-soft">
        <h1 className="font-serif text-2xl font-semibold text-ink-primary">Sign in to write</h1>
        <p className="mt-2 text-sm text-ink-secondary">
          Sign in to draft, submit for review and publish technical articles.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link to="/auth/signin">
            <Button>Sign In</Button>
          </Link>
          <Link to="/auth/signup">
            <Button variant="secondary">Create Account</Button>
          </Link>
        </div>
      </div>
    );
  }

  const needsAuthorProfile = !profile?.canWrite || !profile?.hasAuthorProfile;

  const activateAuthor = async () => {
    setError(null);
    try {
      await articleService.ensureMyAuthorProfile();
      const refreshed = await authService.getCurrentUser();
      setUser(refreshed);
      await queryClient.invalidateQueries({ queryKey: ['studio'] });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not activate your author profile.');
    }
  };

  const runAction = async (articleId: string, action: 'publish' | 'review' | 'delete') => {
    setError(null);
    setBusyId(articleId);
    try {
      if (action === 'publish') await articleService.publishArticle(articleId);
      if (action === 'review') await articleService.submitForReview(articleId);
      if (action === 'delete') await articleService.deleteArticle(articleId);
      await queryClient.invalidateQueries({ queryKey: ['studio'] });
      await queryClient.invalidateQueries({ queryKey: ['articles'] });
      await queryClient.invalidateQueries({ queryKey: ['my-articles'] });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The action failed.');
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-10">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <Badge tone="lavender">
              <Sparkles className="h-3.5 w-3.5" />
              Authoring Studio
            </Badge>
            <h1 className="mt-3 font-serif text-3xl font-semibold text-ink-primary">
              Your editorial workspace
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
              Draft, revise, submit for review and publish. Editors see the full review queue.
            </p>
          </div>
          {!needsAuthorProfile && (
            <Link to="/studio/new">
              <Button leftIcon={<PenSquare className="h-4 w-4" />}>New Article</Button>
            </Link>
          )}
        </div>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm font-medium text-[#B91C1C]"
        >
          {error}
        </div>
      )}

      {needsAuthorProfile ? (
        <div className="rounded-3xl border border-stone-border bg-white p-8 text-center shadow-soft">
          <FileText className="mx-auto h-10 w-10 text-editorial-blue" />
          <h2 className="mt-4 font-serif text-2xl font-semibold text-ink-primary">
            Activate your author profile
          </h2>
          <p className="mx-auto mt-2 max-w-lg text-sm text-ink-secondary">
            Article creation requires an author profile. Activating is idempotent and links the
            profile to your account; your role becomes <span className="font-semibold">author</span>{' '}
            and nothing is published automatically.
          </p>
          <Button className="mt-6" onClick={() => void activateAuthor()}>
            Activate Author Profile
          </Button>
        </div>
      ) : (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center gap-2">
            {STATUS_FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => setStatus(filter.value)}
                className={cn(
                  'rounded-full px-3.5 py-1.5 text-xs font-semibold transition-colors',
                  status === filter.value
                    ? 'bg-editorial-blue text-white'
                    : 'border border-stone-border bg-canvas text-ink-secondary hover:text-ink-primary'
                )}
              >
                {filter.label}
              </button>
            ))}
          </div>

          {loadingArticles ? (
            <div className="rounded-2xl border border-stone-border bg-white p-6 text-sm text-ink-secondary shadow-soft">
              Loading articles...
            </div>
          ) : !page || page.items.length === 0 ? (
            <EmptyState
              icon="search"
              title="No articles in this view"
              description="Start a draft or switch the status filter."
              actionLabel="Write an Article"
              actionTo="/studio/new"
            />
          ) : (
            <div className="space-y-3">
              {page.items.map((article) => {
                const tone = STATUS_TONE[article.status ?? 'draft'] ?? 'amber';
                return (
                  <div
                    key={article.id}
                    className="flex flex-col justify-between gap-4 rounded-2xl border border-stone-border bg-white p-5 shadow-soft sm:flex-row sm:items-center"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={tone}>{article.status ?? 'draft'}</Badge>
                        <Badge tone={article.tone}>{article.categoryLabel}</Badge>
                        <span className="text-xs text-ink-muted">
                          {article.publishedAt
                            ? `Published ${formatDate(article.publishedAt)}`
                            : `Updated ${formatDate(article.publishedAt ?? new Date().toISOString())}`}
                        </span>
                      </div>
                      <Link
                        to={`/studio/${article.id}`}
                        className="mt-2 block font-serif text-lg font-semibold text-ink-primary hover:text-editorial-blue"
                      >
                        {article.title}
                      </Link>
                      {article.excerpt && (
                        <p className="mt-1 line-clamp-1 text-xs text-ink-secondary">{article.excerpt}</p>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <Link to={`/studio/${article.id}`}>
                        <Button
                          variant="secondary"
                          size="sm"
                          leftIcon={<PenSquare className="h-3.5 w-3.5" />}
                        >
                          Edit
                        </Button>
                      </Link>
                      {article.status === 'draft' && (
                        <Button
                          size="sm"
                          variant="subtle"
                          isLoading={busyId === article.id}
                          onClick={() => void runAction(article.id, 'review')}
                          leftIcon={<Send className="h-3.5 w-3.5" />}
                        >
                          Submit for Review
                        </Button>
                      )}
                      {article.status !== 'published' && article.status !== 'archived' && (
                        <Button
                          size="sm"
                          isLoading={busyId === article.id}
                          onClick={() => void runAction(article.id, 'publish')}
                          leftIcon={<Send className="h-3.5 w-3.5" />}
                        >
                          Publish
                        </Button>
                      )}
                      <Button
                        variant="ghost"
                        size="sm"
                        isLoading={busyId === article.id}
                        onClick={() => void runAction(article.id, 'delete')}
                        leftIcon={<Trash2 className="h-3.5 w-3.5 text-[#B91C1C]" />}
                      >
                        {article.status === 'published' ? 'Archive' : 'Delete'}
                      </Button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </section>
      )}
    </div>
  );
}
