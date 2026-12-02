import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { Bookmark, CheckCircle2, Clock, FileText, History, LogOut, Mail, PenSquare, Send, Settings, Sparkles, Trash2 } from 'lucide-react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ONBOARDING_TOPICS } from '@/constants/categories';
import { useArticlesQuery, useAuthorsQuery } from '@/hooks/useArticles';
import {
  useBookmarksQuery,
  useDashboardQuery,
  useReaderActions,
  useReadingHistoryQuery,
} from '@/hooks/useReader';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { AUTH_MODE } from '@/services/apiClient';
import { articleService } from '@/services/articleService';
import { authService } from '@/services/authService';
import { profileSettingsSchema, type ProfileSettingsFormValues } from '@/schemas/validation';
import { useAppStore } from '@/store/useAppStore';
import { ArticleCard } from '@/components/articles/ArticleCard';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { EmptyState } from '@/components/ui/StateViews';
import { NewsletterBanner } from '@/components/newsletter/NewsletterBanner';
import { cn, formatDate } from '@/utils/formatters';

type DashboardTab = 'bookmarks' | 'history' | 'articles' | 'topics' | 'settings';

export default function DashboardPage() {
  useDocumentTitle('Reader Dashboard', 'Manage your saved bookmarks, reading history, authored articles, followed topics, and account settings.');
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [activeTab, setActiveTab] = useState<DashboardTab>('bookmarks');
  const [articleActionError, setArticleActionError] = useState<string | null>(null);
  const [busyArticleId, setBusyArticleId] = useState<string | null>(null);
  const [profileSaved, setProfileSaved] = useState(false);
  const [profileError, setProfileError] = useState<string | null>(null);

  const user = useAppStore((s) => s.user);
  const setUser = useAppStore((s) => s.setUser);
  const updateUserProfile = useAppStore((s) => s.updateUserProfile);
  const signOut = useAppStore((s) => s.signOut);
  const bookmarkedIds = useAppStore((s) => s.bookmarkedIds);
  const readingHistory = useAppStore((s) => s.readingHistory);
  const followedTopics = useAppStore((s) => s.followedTopics);
  const newsletterEmail = useAppStore((s) => s.newsletterEmail);
  const { clearHistory, toggleTopic } = useReaderActions();

  // Server state for a signed-in reader; the persisted store remains the guest's
  // reading room, so the dashboard never depends on mock data when signed in.
  const authenticated = Boolean(user);
  const { data: dashboard } = useDashboardQuery(authenticated);
  const { data: bookmarkPage } = useBookmarksQuery(authenticated);
  const { data: historyPage } = useReadingHistoryQuery(authenticated);
  const { data: myArticlesPage } = useQuery({
    queryKey: ['my-articles'],
    queryFn: () => articleService.getMyArticles({ pageSize: 50 }),
    enabled: authenticated,
  });
  const myArticles = myArticlesPage?.items ?? [];

  const { data: allArticlesData } = useArticlesQuery({ pageSize: 50 });
  const { data: authors = [] } = useAuthorsQuery();
  const allArticles = allArticlesData?.items ?? [];
  const articleMap = Object.fromEntries(allArticles.map((a) => [a.id, a]));
  const authorMap = Object.fromEntries(authors.map((a) => [a.id, a]));

  const bookmarkedArticles = user
    ? bookmarkPage?.items ?? dashboard?.recentBookmarks ?? []
    : bookmarkedIds.map((id) => articleMap[id]).filter(Boolean);

  const historyRows = user
    ? historyPage?.items ?? dashboard?.recentlyRead ?? []
    : readingHistory
        .map((entry) => ({ ...entry, article: articleMap[entry.articleId] }))
        .filter((entry) => Boolean(entry.article));

  const bookmarksCount = user
    ? dashboard?.stats.bookmarksCount ?? bookmarkPage?.total ?? bookmarkedArticles.length
    : bookmarkedArticles.length;
  const articlesReadCount = user
    ? dashboard?.stats.articlesReadCount ?? historyPage?.total ?? historyRows.length
    : historyRows.length;

  const activeUser = user ?? {
    id: 'guest_reader',
    name: 'Guest Reader',
    email: newsletterEmail || 'reader@techblog.dev',
    initials: 'GR',
    role: 'Systems & AI Reader',
    bio: 'Exploring inference systems, distributed consensus, and local-first software.',
    emailVerified: false,
    joinedAt: '2026-11-01',
    newsletterSubscribed: Boolean(newsletterEmail),
  };

  const {
    register,
    handleSubmit,
    formState: { errors },
  } = useForm<ProfileSettingsFormValues>({
    resolver: zodResolver(profileSettingsSchema),
    defaultValues: {
      name: activeUser.name,
      role: activeUser.role ?? 'reader',
      // The API returns `null` for an unset bio; the form validates strings.
      bio: activeUser.bio ?? '',
      newsletterSubscribed: activeUser.newsletterSubscribed,
    },
  });

  const onSaveSettings = async (values: ProfileSettingsFormValues) => {
    setProfileError(null);

    if (user && AUTH_MODE === 'api') {
      try {
        // Only name/bio/username are server-side fields; role and newsletter
        // preferences stay local until later phases own them.
        const updated = await authService.updateProfile({
          name: values.name,
          bio: values.bio,
        });
        setUser(updated);
        updateUserProfile({
          role: values.role,
          newsletterSubscribed: values.newsletterSubscribed,
        });
      } catch (err) {
        setProfileError(err instanceof Error ? err.message : 'Could not save your profile');
        return;
      }
    } else if (!user) {
      setUser({ ...activeUser, ...values });
    } else {
      updateUserProfile(values);
    }

    setProfileSaved(true);
    setTimeout(() => setProfileSaved(false), 2500);
  };

  const handleSignOut = async () => {
    await authService.signOut();
    signOut();
    navigate('/');
  };

  return (
    <div className="space-y-8">
      {/* Profile Header & KPIs */}
      <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-8">
        <div className="flex flex-col justify-between gap-6 md:flex-row md:items-center">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-2xl border border-[#BFDBFE] bg-editorial-blueTint font-serif text-xl font-bold text-editorial-blueDark">
              {activeUser.initials}
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="font-serif text-2xl font-semibold text-ink-primary sm:text-3xl">
                  {activeUser.name}
                </h1>
                <Badge tone={user ? 'sage' : 'amber'}>
                  {user ? 'Signed In' : 'Guest Reading Room'}
                </Badge>
              </div>
              <p className="mt-0.5 text-sm text-ink-secondary">{activeUser.role} · {activeUser.email}</p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {user ? (
              <Button variant="secondary" size="sm" onClick={handleSignOut} leftIcon={<LogOut className="h-3.5 w-3.5" />}>
                Sign Out
              </Button>
            ) : (
              <Link to="/auth/signin">
                <Button size="sm">Sign In to Sync Profile</Button>
              </Link>
            )}
          </div>
        </div>

        <div className="mt-6 grid grid-cols-2 gap-4 border-t border-stone-border pt-6 sm:grid-cols-4">
          <div className="rounded-2xl bg-canvas p-4">
            <p className="text-xs font-semibold text-ink-muted">Saved Bookmarks</p>
            <p className="mt-1 font-serif text-2xl font-bold text-ink-primary">{bookmarksCount}</p>
          </div>
          <div className="rounded-2xl bg-canvas p-4">
            <p className="text-xs font-semibold text-ink-muted">Articles Read</p>
            <p className="mt-1 font-serif text-2xl font-bold text-ink-primary">{articlesReadCount}</p>
          </div>
          <div className="rounded-2xl bg-canvas p-4">
            <p className="text-xs font-semibold text-ink-muted">Followed Topics</p>
            <p className="mt-1 font-serif text-2xl font-bold text-ink-primary">{followedTopics.length}</p>
          </div>
          <div className="rounded-2xl bg-canvas p-4">
            <p className="text-xs font-semibold text-ink-muted">Sunday Dispatch</p>
            <p className="mt-1 font-serif text-lg font-bold text-editorial-sageInk">
              {newsletterEmail || activeUser.newsletterSubscribed ? 'Active' : 'Not Subscribed'}
            </p>
          </div>
        </div>
      </section>

      {/* Dashboard Navigation Tabs */}
      <div role="tablist" aria-label="Dashboard Sections" className="flex flex-wrap gap-2">
        {(
          [
            { id: 'bookmarks', label: `Bookmarks (${bookmarksCount})`, icon: Bookmark },
            { id: 'history', label: `Reading History (${articlesReadCount})`, icon: History },
            ...(user ? [{ id: 'articles' as const, label: `My Articles (${myArticles.length})`, icon: FileText }] : []),
            { id: 'topics', label: `Followed Topics (${followedTopics.length})`, icon: Sparkles },
            { id: 'settings', label: 'Profile & Settings', icon: Settings },
          ] as const
        ).map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            role="tab"
            type="button"
            aria-selected={activeTab === id}
            onClick={() => setActiveTab(id)}
            className={cn(
              'inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold transition-colors',
              activeTab === id
                ? 'bg-editorial-blue text-white'
                : 'border border-stone-border bg-white text-ink-secondary hover:text-ink-primary'
            )}
          >
            <Icon className="h-3.5 w-3.5" />
            <span>{label}</span>
          </button>
        ))}
      </div>

      {/* Tab Content */}
      {activeTab === 'articles' && user && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-serif text-xl font-semibold text-ink-primary">My Articles</h2>
            <Link to="/studio/new">
              <Button size="sm" leftIcon={<PenSquare className="h-3.5 w-3.5" />}>
                Write Article
              </Button>
            </Link>
          </div>

          {articleActionError && (
            <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
              {articleActionError}
            </div>
          )}

          {myArticles.length === 0 ? (
            <EmptyState
              icon="search"
              title="No authored articles yet"
              description="Write your first technical essay, save drafts, and publish directly to TechBlog."
              actionLabel="Write Your First Article"
              actionTo="/studio/new"
            />
          ) : (
            <div className="space-y-3">
              {myArticles.map((art) => (
                <div
                  key={art.id}
                  className="flex flex-col justify-between gap-4 rounded-2xl border border-stone-border bg-white p-5 shadow-soft sm:flex-row sm:items-center"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={art.status === 'published' ? 'sage' : art.status === 'archived' ? 'rose' : 'amber'}>
                        {art.status ?? 'draft'}
                      </Badge>
                      <Badge tone={art.tone}>{art.categoryLabel}</Badge>
                    </div>
                    <Link
                      to={`/article/${art.slug}`}
                      className="mt-2 block font-serif text-lg font-semibold text-ink-primary hover:text-editorial-blue"
                    >
                      {art.title}
                    </Link>
                    {art.excerpt && (
                      <p className="mt-1 line-clamp-1 text-xs text-ink-secondary">{art.excerpt}</p>
                    )}
                  </div>

                  <div className="flex flex-wrap items-center gap-2">
                    <Link to={`/studio/${art.id}`}>
                      <Button variant="secondary" size="sm" leftIcon={<PenSquare className="h-3.5 w-3.5" />}>
                        Edit
                      </Button>
                    </Link>
                    {art.status !== 'published' && (
                      <Button
                        size="sm"
                        isLoading={busyArticleId === art.id}
                        onClick={async () => {
                          setArticleActionError(null);
                          setBusyArticleId(art.id);
                          try {
                            await articleService.publishArticle(art.id);
                            await queryClient.invalidateQueries({ queryKey: ['my-articles'] });
                            await queryClient.invalidateQueries({ queryKey: ['articles'] });
                          } catch (err) {
                            setArticleActionError(err instanceof Error ? err.message : 'Failed to publish article.');
                          } finally {
                            setBusyArticleId(null);
                          }
                        }}
                        leftIcon={<Send className="h-3.5 w-3.5" />}
                      >
                        Publish
                      </Button>
                    )}
                    <Button
                      variant="ghost"
                      size="sm"
                      isLoading={busyArticleId === art.id}
                      onClick={async () => {
                        setArticleActionError(null);
                        setBusyArticleId(art.id);
                        try {
                          await articleService.deleteArticle(art.id);
                          await queryClient.invalidateQueries({ queryKey: ['my-articles'] });
                          await queryClient.invalidateQueries({ queryKey: ['articles'] });
                        } catch (err) {
                          setArticleActionError(err instanceof Error ? err.message : 'Failed to delete article.');
                        } finally {
                          setBusyArticleId(null);
                        }
                      }}
                      leftIcon={<Trash2 className="h-3.5 w-3.5 text-[#B91C1C]" />}
                    >
                      {art.status === 'published' ? 'Archive' : 'Delete'}
                    </Button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      )}

      {activeTab === 'bookmarks' && (
        <section>
          {bookmarkedArticles.length === 0 ? (
            <EmptyState
              icon="bookmarks"
              title="Your reading shelf is empty"
              description="Bookmark any essay while browsing or reading to keep it queued here."
              actionLabel="Explore Articles"
              actionTo="/explore"
            />
          ) : (
            <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {bookmarkedArticles.map((article) => (
                <ArticleCard key={article.id} article={article} author={authorMap[article.authorId]} />
              ))}
            </div>
          )}
        </section>
      )}

      {activeTab === 'history' && (
        <section className="space-y-4">
          {historyRows.length === 0 ? (
            <EmptyState
              icon="bookmarks"
              title="No reading history recorded yet"
              description="Open any monograph to automatically track your reading progress."
              actionLabel="Start Reading"
              actionTo="/explore"
            />
          ) : (
            <>
              <div className="flex justify-end">
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => void clearHistory()}
                  leftIcon={<Trash2 className="h-3.5 w-3.5" />}
                >
                  Clear History
                </Button>
              </div>
              <div className="space-y-3">
                {historyRows.map((entry) => {
                  const art = entry.article ?? articleMap[entry.articleId];
                  if (!art) return null;
                  return (
                    <div
                      key={entry.articleId}
                      className="flex flex-col justify-between gap-4 rounded-2xl border border-stone-border bg-white p-5 shadow-soft sm:flex-row sm:items-center"
                    >
                      <div>
                        <Badge tone={art.tone}>{art.categoryLabel}</Badge>
                        <Link to={`/article/${art.slug}`}>
                          <h3 className="mt-2 font-serif text-lg font-semibold text-ink-primary hover:text-editorial-blue">
                            {art.title}
                          </h3>
                        </Link>
                        <p className="mt-1 inline-flex items-center gap-1.5 text-xs text-ink-muted">
                          <Clock className="h-3.5 w-3.5" />
                          Last read {formatDate(entry.lastReadAt)}
                        </p>
                      </div>
                      <div className="w-full sm:w-48">
                        <div className="flex justify-between text-xs font-semibold">
                          <span className="text-ink-secondary">
                            {entry.completed ? 'Completed' : 'In Progress'}
                          </span>
                          <span className="text-editorial-blue">{entry.progressPercent}%</span>
                        </div>
                        <div className="mt-1.5 h-2 w-full overflow-hidden rounded-full bg-canvas-subtle">
                          <div
                            className="h-full rounded-full bg-editorial-blue"
                            style={{ width: `${entry.progressPercent}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </section>
      )}

      {activeTab === 'topics' && (
        <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-8">
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="font-serif text-2xl font-semibold text-ink-primary">Followed Topics</h2>
              <p className="text-xs text-ink-secondary">
                Toggle topics below to immediately update your Recommended For You stream.
              </p>
            </div>
            <Link to="/recommended">
              <Button size="sm">View Personalized Feed →</Button>
            </Link>
          </div>
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {ONBOARDING_TOPICS.map((topic) => {
              const followed = followedTopics.includes(topic.id);
              return (
                <button
                  key={topic.id}
                  type="button"
                  onClick={() => toggleTopic(topic.id)}
                  className={cn(
                    'flex items-center justify-between rounded-2xl border p-4 text-left transition-colors',
                    followed
                      ? 'border-editorial-blue bg-editorial-blueTint/40'
                      : 'border-stone-border bg-canvas hover:bg-white'
                  )}
                >
                  <div>
                    <p className="font-serif text-base font-semibold text-ink-primary">{topic.label}</p>
                    <p className="text-xs text-ink-secondary">{topic.subtitle}</p>
                  </div>
                  <span
                    className={cn(
                      'rounded-full px-3 py-1 text-xs font-semibold',
                      followed ? 'bg-editorial-blue text-white' : 'bg-white text-ink-secondary'
                    )}
                  >
                    {followed ? 'Following' : 'Follow'}
                  </span>
                </button>
              );
            })}
          </div>
        </section>
      )}

      {activeTab === 'settings' && (
        <div className="space-y-8">
          <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-8">
            <h2 className="font-serif text-2xl font-semibold text-ink-primary">
              Profile & Account Preferences
            </h2>
            <p className="mt-1 text-xs text-ink-secondary">
              Your name and bio are saved to your Tech Blog account.
            </p>

            {profileError && (
              <div role="alert" className="mt-4 rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3 text-xs font-medium text-[#DC2626]">
                {profileError}
              </div>
            )}

            {profileSaved && (
              <div
                role="status"
                className="mt-4 flex items-center gap-2 rounded-xl border border-[#A7F3D0] bg-editorial-sageTint px-4 py-3 text-xs font-semibold text-editorial-sageInk"
              >
                <CheckCircle2 className="h-4 w-4" />
                <span>Profile preferences updated.</span>
              </div>
            )}

            <form onSubmit={handleSubmit(onSaveSettings)} className="mt-6 space-y-4 max-w-xl">
              <Input label="Display Name" error={errors.name?.message} {...register('name')} />
              <Input label="Engineering Role / Title" error={errors.role?.message} {...register('role')} />
              <div>
                <label htmlFor="bio-field" className="mb-1.5 block text-xs font-semibold text-ink-primary">
                  Short Bio
                </label>
                <textarea
                  id="bio-field"
                  rows={3}
                  {...register('bio')}
                  className="w-full rounded-xl border border-stone-input bg-white p-3 text-sm text-ink-primary focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
                />
                {errors.bio && (
                  <p className="mt-1 text-xs font-medium text-[#DC2626]">{errors.bio.message}</p>
                )}
              </div>
              <label className="flex items-center gap-2.5 text-xs font-medium text-ink-primary">
                <input
                  type="checkbox"
                  {...register('newsletterSubscribed')}
                  className="h-4 w-4 rounded border-stone-input text-editorial-blue"
                />
                <Mail className="h-3.5 w-3.5 text-editorial-blue" />
                Receive the Sunday Systems Dispatch newsletter
              </label>
              <Button type="submit">Save Account Settings</Button>
            </form>
          </section>

          <NewsletterBanner compact />
        </div>
      )}
    </div>
  );
}
