import { Component, type ErrorInfo, type ReactNode } from 'react';
import { AlertTriangle, BookOpen, RefreshCw, SearchX } from 'lucide-react';
import { Link } from 'react-router-dom';
import { Button } from './Button';

export function ArticleCardSkeleton() {
  return (
    <div
      aria-hidden="true"
      className="flex flex-col rounded-2xl border border-stone-border bg-white p-4 shadow-soft"
    >
      <div className="h-40 w-full animate-pulse rounded-xl bg-canvas-subtle" />
      <div className="mt-4 h-5 w-28 animate-pulse rounded-full bg-canvas-subtle" />
      <div className="mt-3 h-6 w-11/12 animate-pulse rounded-lg bg-canvas-subtle" />
      <div className="mt-2 h-6 w-3/4 animate-pulse rounded-lg bg-canvas-subtle" />
      <div className="mt-3 h-4 w-full animate-pulse rounded bg-canvas-subtle" />
      <div className="mt-6 flex items-center gap-3 pt-2">
        <div className="h-8 w-8 animate-pulse rounded-full bg-canvas-subtle" />
        <div className="h-4 w-32 animate-pulse rounded bg-canvas-subtle" />
      </div>
    </div>
  );
}

export function ArticleGridSkeleton({ count = 6 }: { count?: number }) {
  return (
    <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3" role="status" aria-label="Loading articles">
      {Array.from({ length: count }).map((_, idx) => (
        <ArticleCardSkeleton key={idx} />
      ))}
    </div>
  );
}

interface EmptyStateProps {
  title: string;
  description: string;
  icon?: 'search' | 'bookmarks';
  actionLabel?: string;
  actionTo?: string;
  onAction?: () => void;
}

export function EmptyState({
  title,
  description,
  icon = 'search',
  actionLabel,
  actionTo,
  onAction,
}: EmptyStateProps) {
  return (
    <div className="flex flex-col items-center justify-center rounded-3xl border border-stone-border bg-white px-6 py-16 text-center shadow-soft">
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-editorial-lavenderTint text-editorial-lavenderInk">
        {icon === 'bookmarks' ? <BookOpen className="h-6 w-6" /> : <SearchX className="h-6 w-6" />}
      </div>
      <h3 className="mt-5 font-serif text-2xl font-semibold text-ink-primary">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-ink-secondary">{description}</p>
      {actionLabel && (
        <div className="mt-6">
          {actionTo ? (
            <Link to={actionTo}>
              <Button>{actionLabel}</Button>
            </Link>
          ) : (
            <Button onClick={onAction}>{actionLabel}</Button>
          )}
        </div>
      )}
    </div>
  );
}

interface ErrorStateProps {
  title?: string;
  message?: string;
  onRetry?: () => void;
}

export function ErrorState({
  title = 'Unable to load editorial content',
  message = 'An unexpected error interrupted this request. Please retry or return to the main publication index.',
  onRetry,
}: ErrorStateProps) {
  return (
    <div
      role="alert"
      className="flex flex-col items-center justify-center rounded-3xl border border-[#FECACA] bg-white px-6 py-14 text-center shadow-soft"
    >
      <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-[#FEF2F2] text-[#DC2626]">
        <AlertTriangle className="h-6 w-6" />
      </div>
      <h3 className="mt-4 font-serif text-2xl font-semibold text-ink-primary">{title}</h3>
      <p className="mt-2 max-w-md text-sm leading-relaxed text-ink-secondary">{message}</p>
      {onRetry && (
        <div className="mt-6">
          <Button onClick={onRetry} leftIcon={<RefreshCw className="h-4 w-4" />}>
            Retry Request
          </Button>
        </div>
      )}
    </div>
  );
}

interface ErrorBoundaryState {
  hasError: boolean;
  errorMessage: string;
}

export class AppErrorBoundary extends Component<{ children: ReactNode }, ErrorBoundaryState> {
  state: ErrorBoundaryState = { hasError: false, errorMessage: '' };

  static getDerivedStateFromError(error: Error): ErrorBoundaryState {
    return { hasError: true, errorMessage: error.message || 'Unexpected rendering error' };
  }

  componentDidCatch(error: Error, info: ErrorInfo) {
    console.error('Tech Blog ErrorBoundary:', error, info);
  }

  render() {
    if (this.state.hasError) {
      return (
        <div className="flex min-h-screen items-center justify-center bg-canvas p-6">
          <div className="max-w-lg">
            <ErrorState
              title="Something went wrong in the reading room"
              message={this.state.errorMessage}
              onRetry={() => {
                this.setState({ hasError: false, errorMessage: '' });
                window.location.assign('/');
              }}
            />
          </div>
        </div>
      );
    }
    return this.props.children;
  }
}
