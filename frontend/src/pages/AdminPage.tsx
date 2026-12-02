import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Archive,
  CheckCircle2,
  FileText,
  FolderTree,
  LayoutDashboard,
  Plus,
  ShieldCheck,
  Tags,
  Trash2,
  Users,
} from 'lucide-react';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { articleService } from '@/services/articleService';
import { adminService } from '@/services/adminService';
import { useAppStore } from '@/store/useAppStore';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { EmptyState } from '@/components/ui/StateViews';
import { cn, formatDate } from '@/utils/formatters';
import type { Article } from '@/types';

type AdminTab = 'overview' | 'review' | 'users' | 'taxonomy';

const TABS: Array<{ id: AdminTab; label: string; icon: typeof LayoutDashboard }> = [
  { id: 'overview', label: 'Overview', icon: LayoutDashboard },
  { id: 'review', label: 'Review Queue', icon: FileText },
  { id: 'users', label: 'Accounts', icon: Users },
  { id: 'taxonomy', label: 'Taxonomy', icon: FolderTree },
];

const STATUS_LABELS: Record<string, string> = {
  draft: 'Drafts',
  in_review: 'In Review',
  published: 'Published',
  archived: 'Archived',
};

function StatCard({ label, value, hint }: { label: string; value: number; hint: string }) {
  return (
    <div className="rounded-2xl border border-stone-border bg-white p-5 shadow-soft">
      <p className="text-xs font-bold uppercase tracking-wider text-ink-muted">{label}</p>
      <p className="mt-2 font-serif text-3xl font-semibold text-ink-primary">{value}</p>
      <p className="mt-1 text-xs text-ink-secondary">{hint}</p>
    </div>
  );
}

function ReviewRow({
  article,
  busyId,
  onAction,
}: {
  article: Article;
  busyId: string | null;
  onAction: (article: Article, action: 'publish' | 'archive') => void;
}) {
  return (
    <div className="flex flex-col justify-between gap-3 rounded-2xl border border-stone-border bg-white p-5 shadow-soft sm:flex-row sm:items-center">
      <div className="min-w-0">
        <div className="flex flex-wrap items-center gap-2">
          <Badge tone="lavender">in review</Badge>
          <Badge tone="blue">{article.categoryLabel}</Badge>
          <span className="text-xs text-ink-muted">
            {article.status === 'published' && article.publishedAt
              ? `Published ${formatDate(article.publishedAt)}`
              : 'Awaiting an editorial decision'}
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
        <Button
          size="sm"
          isLoading={busyId === article.id}
          onClick={() => onAction(article, 'publish')}
          leftIcon={<CheckCircle2 className="h-3.5 w-3.5" />}
        >
          Publish
        </Button>
        <Button
          size="sm"
          variant="secondary"
          isLoading={busyId === article.id}
          onClick={() => onAction(article, 'archive')}
          leftIcon={<Archive className="h-3.5 w-3.5" />}
        >
          Archive
        </Button>
      </div>
    </div>
  );
}

export default function AdminPage() {
  useDocumentTitle('Editorial Administration', 'Publication health, accounts, review queue and taxonomy.');

  const user = useAppStore((s) => s.user);
  const authStatus = useAppStore((s) => s.authStatus);
  const queryClient = useQueryClient();
  const [tab, setTab] = useState<AdminTab>('overview');
  const [busyId, setBusyId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [categoryName, setCategoryName] = useState('');
  const [tagName, setTagName] = useState('');
  const [taxonomyBusy, setTaxonomyBusy] = useState(false);
  const [userRole, setUserRole] = useState('');

  const isEditorial = Boolean(user && (user.role === 'editor' || user.role === 'admin'));

  const { data: overview, isLoading: overviewLoading } = useQuery({
    queryKey: ['admin', 'overview'],
    queryFn: () => adminService.getOverview(),
    enabled: isEditorial,
  });

  const { data: reviewPage, isLoading: reviewLoading } = useQuery({
    queryKey: ['admin', 'review'],
    queryFn: () => articleService.getStudioArticles({ status: 'in_review', pageSize: 50 }),
    enabled: isEditorial && tab === 'review',
  });

  const { data: usersPage, isLoading: usersLoading } = useQuery({
    queryKey: ['admin', 'users', userRole],
    queryFn: () => adminService.listUsers({ pageSize: 50, role: userRole || undefined }),
    enabled: isEditorial && tab === 'users',
  });

  const { data: categories = [] } = useQuery({
    queryKey: ['admin', 'categories'],
    queryFn: () => adminService.listCategories(),
    enabled: isEditorial && tab === 'taxonomy',
  });

  const { data: tags = [] } = useQuery({
    queryKey: ['admin', 'tags'],
    queryFn: () => adminService.listTags(),
    enabled: isEditorial && tab === 'taxonomy',
  });

  const refreshAdmin = async () => {
    await queryClient.invalidateQueries({ queryKey: ['admin'] });
    await queryClient.invalidateQueries({ queryKey: ['studio'] });
    await queryClient.invalidateQueries({ queryKey: ['articles'] });
    await queryClient.invalidateQueries({ queryKey: ['categories'] });
    await queryClient.invalidateQueries({ queryKey: ['tags'] });
  };

  const runReviewAction = async (article: Article, action: 'publish' | 'archive') => {
    setError(null);
    setBusyId(article.id);
    try {
      if (action === 'publish') await articleService.publishArticle(article.id);
      else await articleService.archiveArticle(article.id);
      await refreshAdmin();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The editorial action failed.');
    } finally {
      setBusyId(null);
    }
  };

  const createCategory = async () => {
    const name = categoryName.trim();
    if (!name) return;
    setError(null);
    setTaxonomyBusy(true);
    try {
      await adminService.createCategory(name);
      setCategoryName('');
      await refreshAdmin();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the category.');
    } finally {
      setTaxonomyBusy(false);
    }
  };

  const createTag = async () => {
    const name = tagName.trim();
    if (!name) return;
    setError(null);
    setTaxonomyBusy(true);
    try {
      await adminService.createTag(name);
      setTagName('');
      await refreshAdmin();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not create the tag.');
    } finally {
      setTaxonomyBusy(false);
    }
  };

  const deleteCategory = async (id: string) => {
    setError(null);
    setTaxonomyBusy(true);
    try {
      await adminService.deleteCategory(id);
      await refreshAdmin();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete the category.');
    } finally {
      setTaxonomyBusy(false);
    }
  };

  const deleteTag = async (id: string) => {
    setError(null);
    setTaxonomyBusy(true);
    try {
      await adminService.deleteTag(id);
      await refreshAdmin();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not delete the tag.');
    } finally {
      setTaxonomyBusy(false);
    }
  };

  if (authStatus === 'loading') {
    return (
      <div className="mx-auto max-w-5xl rounded-3xl border border-stone-border bg-white p-8 shadow-soft">
        <p className="text-sm text-ink-secondary">Checking your editorial permissions...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-stone-border bg-white p-8 text-center shadow-soft">
        <ShieldCheck className="mx-auto h-10 w-10 text-editorial-blue" />
        <h1 className="mt-4 font-serif text-2xl font-semibold text-ink-primary">Editorial access</h1>
        <p className="mt-2 text-sm text-ink-secondary">
          Sign in with an editor or administrator account to open the administration console.
        </p>
        <Link to="/auth/signin" className="mt-6 inline-block">
          <Button>Sign In</Button>
        </Link>
      </div>
    );
  }

  if (!isEditorial) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-stone-border bg-white p-8 text-center shadow-soft">
        <ShieldCheck className="mx-auto h-10 w-10 text-ink-muted" />
        <h1 className="mt-4 font-serif text-2xl font-semibold text-ink-primary">
          Editors and administrators only
        </h1>
        <p className="mt-2 text-sm text-ink-secondary">
          Your account role is <span className="font-semibold">{user.role}</span>. The authoring
          studio remains available at <span className="font-semibold">/studio</span>.
        </p>
        <Link to="/studio" className="mt-6 inline-block">
          <Button variant="secondary">Open Studio</Button>
        </Link>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-10">
        <Badge tone="lavender">
          <ShieldCheck className="h-3.5 w-3.5" />
          Editorial Administration
        </Badge>
        <h1 className="mt-3 font-serif text-3xl font-semibold text-ink-primary">
          Publication control room
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
          Review submitted work, inspect the account directory and maintain the publication
          taxonomy. Role changes remain an explicit operator CLI action.
        </p>
      </div>

      {error && (
        <div
          role="alert"
          className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm font-medium text-[#B91C1C]"
        >
          {error}
        </div>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {TABS.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={cn(
              'inline-flex items-center gap-2 rounded-full px-4 py-2 text-xs font-semibold transition-colors',
              tab === id
                ? 'bg-editorial-blue text-white'
                : 'border border-stone-border bg-white text-ink-secondary hover:text-ink-primary'
            )}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </div>

      {tab === 'overview' && (
        <section className="space-y-6">
          {overviewLoading || !overview ? (
            <div className="rounded-2xl border border-stone-border bg-white p-6 text-sm text-ink-secondary shadow-soft">
              Loading publication health...
            </div>
          ) : (
            <>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-5">
                <StatCard label="Accounts" value={overview.usersTotal} hint="Registered readers and staff" />
                <StatCard label="Authors" value={overview.authorsTotal} hint="Author profiles" />
                <StatCard label="Articles" value={overview.articlesTotal} hint="All workflow states" />
                <StatCard label="Categories" value={overview.categoriesTotal} hint="Publication sections" />
                <StatCard label="Tags" value={overview.tagsTotal} hint="Editorial vocabulary" />
              </div>

              <div className="rounded-2xl border border-stone-border bg-white p-6 shadow-soft">
                <h2 className="font-serif text-xl font-semibold text-ink-primary">Workflow status</h2>
                <div className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  {Object.entries(STATUS_LABELS).map(([status, label]) => (
                    <div key={status} className="rounded-xl bg-canvas-subtle/60 p-4">
                      <p className="text-xs font-semibold uppercase tracking-wide text-ink-muted">{label}</p>
                      <p className="mt-1 font-serif text-2xl font-semibold text-ink-primary">
                        {overview.articlesByStatus[status] ?? 0}
                      </p>
                    </div>
                  ))}
                </div>
              </div>

              <div className="grid gap-6 lg:grid-cols-2">
                <div className="rounded-2xl border border-stone-border bg-white p-6 shadow-soft">
                  <div className="flex items-center justify-between">
                    <h2 className="font-serif text-xl font-semibold text-ink-primary">Review queue</h2>
                    <button
                      type="button"
                      onClick={() => setTab('review')}
                      className="text-xs font-semibold text-editorial-blue hover:underline"
                    >
                      Open queue
                    </button>
                  </div>
                  {overview.reviewQueue.length === 0 ? (
                    <p className="mt-4 text-sm text-ink-secondary">Nothing is waiting for review.</p>
                  ) : (
                    <ul className="mt-4 space-y-3">
                      {overview.reviewQueue.map((article) => (
                        <li key={article.id} className="rounded-xl bg-canvas-subtle/60 p-3">
                          <Link
                            to={`/studio/${article.id}`}
                            className="text-sm font-semibold text-ink-primary hover:text-editorial-blue"
                          >
                            {article.title}
                          </Link>
                          <p className="text-xs text-ink-muted">{article.categoryLabel}</p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="rounded-2xl border border-stone-border bg-white p-6 shadow-soft">
                  <h2 className="font-serif text-xl font-semibold text-ink-primary">Newest accounts</h2>
                  <ul className="mt-4 space-y-3">
                    {overview.recentUsers.map((account) => (
                      <li key={account.id} className="flex items-center justify-between gap-3 text-sm">
                        <div className="min-w-0">
                          <p className="truncate font-semibold text-ink-primary">{account.name}</p>
                          <p className="truncate text-xs text-ink-muted">{account.email}</p>
                        </div>
                        <Badge tone={account.role === 'admin' ? 'rose' : account.role === 'editor' ? 'lavender' : 'blue'}>
                          {account.role}
                        </Badge>
                      </li>
                    ))}
                  </ul>
                </div>
              </div>
            </>
          )}
        </section>
      )}

      {tab === 'review' && (
        <section className="space-y-4">
          {reviewLoading ? (
            <div className="rounded-2xl border border-stone-border bg-white p-6 text-sm text-ink-secondary shadow-soft">
              Loading the review queue...
            </div>
          ) : !reviewPage || reviewPage.items.length === 0 ? (
            <EmptyState
              icon="search"
              title="The review queue is clear"
              description="Submitted articles will appear here for publishing or archiving."
              actionLabel="Back to overview"
              actionTo="/admin"
            />
          ) : (
            reviewPage.items.map((article) => (
              <ReviewRow
                key={article.id}
                article={article}
                busyId={busyId}
                onAction={(item, action) => void runReviewAction(item, action)}
              />
            ))
          )}
        </section>
      )}

      {tab === 'users' && (
        <section className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h2 className="font-serif text-xl font-semibold text-ink-primary">Accounts</h2>
            <select
              value={userRole}
              onChange={(event) => setUserRole(event.target.value)}
              className="h-9 rounded-lg border border-stone-input bg-white px-3 text-xs text-ink-primary"
              aria-label="Filter accounts by role"
            >
              <option value="">All roles</option>
              <option value="reader">Reader</option>
              <option value="author">Author</option>
              <option value="editor">Editor</option>
              <option value="admin">Admin</option>
            </select>
          </div>
          {usersLoading ? (
            <div className="rounded-2xl border border-stone-border bg-white p-6 text-sm text-ink-secondary shadow-soft">
              Loading accounts...
            </div>
          ) : !usersPage || usersPage.items.length === 0 ? (
            <p className="rounded-2xl border border-stone-border bg-white p-6 text-sm text-ink-secondary shadow-soft">
              No accounts match this filter.
            </p>
          ) : (
            <div className="overflow-hidden rounded-2xl border border-stone-border bg-white shadow-soft">
              <table className="w-full text-left text-sm">
                <thead className="bg-canvas-subtle/70 text-xs uppercase tracking-wide text-ink-muted">
                  <tr>
                    <th className="px-4 py-3 font-semibold">Name</th>
                    <th className="px-4 py-3 font-semibold">Email</th>
                    <th className="px-4 py-3 font-semibold">Role</th>
                    <th className="px-4 py-3 font-semibold">Verified</th>
                    <th className="px-4 py-3 font-semibold">Joined</th>
                  </tr>
                </thead>
                <tbody>
                  {usersPage.items.map((account) => (
                    <tr key={account.id} className="border-t border-stone-border/70">
                      <td className="px-4 py-3 font-medium text-ink-primary">{account.name}</td>
                      <td className="px-4 py-3 text-ink-secondary">{account.email}</td>
                      <td className="px-4 py-3">
                        <Badge tone={account.role === 'admin' ? 'rose' : account.role === 'editor' ? 'lavender' : 'blue'}>
                          {account.role}
                        </Badge>
                      </td>
                      <td className="px-4 py-3 text-ink-secondary">
                        {account.emailVerified ? 'Yes' : 'No'}
                      </td>
                      <td className="px-4 py-3 text-ink-secondary">{formatDate(account.joinedAt)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
          {usersPage && usersPage.total > usersPage.items.length && (
            <p className="text-xs text-ink-muted">
              Showing {usersPage.items.length} of {usersPage.total} accounts.
            </p>
          )}
        </section>
      )}

      {tab === 'taxonomy' && (
        <section className="grid gap-6 lg:grid-cols-2">
          <div className="rounded-2xl border border-stone-border bg-white p-6 shadow-soft">
            <h2 className="font-serif text-xl font-semibold text-ink-primary">Categories</h2>
            <div className="mt-4 flex gap-2">
              <input
                value={categoryName}
                onChange={(event) => setCategoryName(event.target.value)}
                placeholder="New category name"
                aria-label="New category name"
                className="h-9 flex-1 rounded-lg border border-stone-input bg-white px-3 text-sm text-ink-primary"
              />
              <Button
                size="sm"
                isLoading={taxonomyBusy}
                onClick={() => void createCategory()}
                leftIcon={<Plus className="h-3.5 w-3.5" />}
              >
                Add
              </Button>
            </div>
            <ul className="mt-4 divide-y divide-stone-border/70">
              {categories.map((category) => (
                <li key={category.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink-primary">{category.name}</p>
                    <p className="text-xs text-ink-muted">
                      {category.slug} · {category.articleCount} published
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void deleteCategory(category.id)}
                    className="rounded-lg p-2 text-ink-muted hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                    aria-label={`Delete category ${category.name}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-stone-border bg-white p-6 shadow-soft">
            <h2 className="font-serif text-xl font-semibold text-ink-primary">
              <Tags className="mr-2 inline h-5 w-5 text-editorial-blue" />
              Tags
            </h2>
            <div className="mt-4 flex gap-2">
              <input
                value={tagName}
                onChange={(event) => setTagName(event.target.value)}
                placeholder="New tag name"
                aria-label="New tag name"
                className="h-9 flex-1 rounded-lg border border-stone-input bg-white px-3 text-sm text-ink-primary"
              />
              <Button
                size="sm"
                isLoading={taxonomyBusy}
                onClick={() => void createTag()}
                leftIcon={<Plus className="h-3.5 w-3.5" />}
              >
                Add
              </Button>
            </div>
            <ul className="mt-4 divide-y divide-stone-border/70">
              {tags.map((tag) => (
                <li key={tag.id} className="flex items-center justify-between gap-3 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink-primary">{tag.name}</p>
                    <p className="text-xs text-ink-muted">
                      {tag.slug} · {tag.articleCount} published
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() => void deleteTag(tag.id)}
                    className="rounded-lg p-2 text-ink-muted hover:bg-[#FEF2F2] hover:text-[#B91C1C]"
                    aria-label={`Delete tag ${tag.name}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}
    </div>
  );
}
