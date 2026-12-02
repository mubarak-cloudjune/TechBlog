import { useCallback, useEffect, useRef } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { readerService } from '@/services/readerService';
import { useAppStore } from '@/store/useAppStore';
import type { ReadingHistoryEntry } from '@/types';

const errorMessage = (error: unknown, fallback: string): string => {
  // A blocked/offline request surfaces Axios' "Network Error"; the action-specific
  // fallback is more useful to a reader than the transport string.
  if (error instanceof Error && error.message && !/network error/i.test(error.message)) {
    return error.message;
  }
  return fallback;
};

/** Query keys for reader server state. `['reader', ...]` is the shared prefix. */
export const readerKeys = {
  all: ['reader'] as const,
  dashboard: ['reader', 'dashboard'] as const,
  bookmarks: ['reader', 'bookmarks'] as const,
  history: ['reader', 'history'] as const,
  myTopics: ['reader', 'topics'] as const,
  topics: ['topics'] as const,
};

const STALE = 1000 * 60;

/**
 * Hydrate the persisted Zustand reader state from the backend once per session.
 *
 * Runs only for an authenticated user and only until that account's state has
 * been loaded; local mutations then keep the store current until the next load.
 */
export function useReaderBootstrap(): void {
  const userId = useAppStore((s) => s.user?.id ?? null);
  const hydratedFor = useAppStore((s) => s.readerHydratedFor);
  const hydrateReaderState = useAppStore((s) => s.hydrateReaderState);

  const { data } = useQuery({
    queryKey: ['reader', 'bootstrap', userId],
    queryFn: async () => {
      const [bookmarks, likes, history, topics, authors] = await Promise.all([
        readerService.getBookmarks(),
        readerService.getLikedArticles(),
        readerService.getReadingHistory(),
        readerService.getMyTopics(),
        readerService.getFollowedAuthors(),
      ]);

      const entries: ReadingHistoryEntry[] = history.items.map((entry) => ({
        articleId: entry.articleId,
        lastReadAt: entry.lastReadAt,
        progressPercent: entry.progressPercent,
        completed: entry.completed,
      }));

      return {
        bookmarkedIds: bookmarks.items.map((article) => article.id),
        likedIds: likes.items.map((article) => article.id),
        readingHistory: entries,
        followedTopics: topics.map((topic) => topic.slug),
        followedAuthorIds: authors.map((author) => author.id),
      };
    },
    enabled: Boolean(userId) && hydratedFor !== userId,
    // Always re-read after a sign-out/sign-in cycle rather than trusting the
    // cache from the previous session.
    staleTime: 0,
  });

  useEffect(() => {
    if (!data || !userId) return;
    hydrateReaderState({ ...data, userId });
  }, [data, userId, hydrateReaderState]);
}

// --------------------------------------------------------------------- reads

export function useDashboardQuery(enabled = true) {
  return useQuery({
    queryKey: readerKeys.dashboard,
    queryFn: () => readerService.getDashboard(),
    enabled,
    staleTime: STALE,
  });
}

export function useBookmarksQuery(enabled = true) {
  return useQuery({
    queryKey: readerKeys.bookmarks,
    queryFn: () => readerService.getBookmarks(),
    enabled,
    staleTime: STALE,
  });
}

export function useReadingHistoryQuery(enabled = true) {
  return useQuery({
    queryKey: readerKeys.history,
    queryFn: () => readerService.getReadingHistory(),
    enabled,
    staleTime: STALE,
  });
}

export function useLikeStatusQuery(articleId: string | undefined) {
  return useQuery({
    queryKey: ['reader', 'like-status', articleId],
    queryFn: () => readerService.getLikeStatus(articleId as string),
    enabled: Boolean(articleId),
    staleTime: 1000 * 30,
  });
}

export function useTopicsQuery() {
  return useQuery({
    queryKey: readerKeys.topics,
    queryFn: () => readerService.getTopics(),
    staleTime: 1000 * 60 * 30,
  });
}

export function useFollowStatusQuery(authorId: string | undefined) {
  const authenticated = useAppStore((s) => Boolean(s.user));
  return useQuery({
    queryKey: ['reader', 'follow', authorId],
    queryFn: () => readerService.getFollowStatus(authorId as string),
    enabled: Boolean(authorId) && authenticated,
    staleTime: STALE,
  });
}

// ------------------------------------------------------------------- actions

/**
 * Reader mutations with optimistic updates.
 *
 * The store is flipped immediately; the API call follows; a failure rolls the
 * local state back and sets `interactionError`, which `MainLayout` surfaces.
 * Signed-out visitors keep the original local-only behaviour.
 */
export function useReaderActions() {
  const queryClient = useQueryClient();
  const userId = useAppStore((s) => s.user?.id ?? null);

  const setInteractionError = useAppStore((s) => s.setInteractionError);
  const toggleBookmarkLocal = useAppStore((s) => s.toggleBookmark);
  const toggleLikeLocal = useAppStore((s) => s.toggleLike);
  const toggleTopicLocal = useAppStore((s) => s.toggleTopic);
  const toggleFollowLocal = useAppStore((s) => s.toggleFollowAuthor);
  const setFollowedTopicsLocal = useAppStore((s) => s.setFollowedTopics);
  const setReadingHistory = useAppStore((s) => s.setReadingHistory);

  const refreshReader = useCallback(() => {
    queryClient.invalidateQueries({ queryKey: readerKeys.all });
  }, [queryClient]);

  const toggleBookmark = useCallback(
    async (articleId: string) => {
      const wasBookmarked =
        useAppStore.getState().bookmarkedIds.includes(articleId);
      toggleBookmarkLocal(articleId);
      setInteractionError(null);
      if (!userId) return;

      try {
        if (wasBookmarked) await readerService.removeBookmark(articleId);
        else await readerService.addBookmark(articleId);
        refreshReader();
      } catch (error) {
        const nowBookmarked =
          useAppStore.getState().bookmarkedIds.includes(articleId);
        if (nowBookmarked !== wasBookmarked) toggleBookmarkLocal(articleId);
        setInteractionError(
          errorMessage(error, 'Could not update your bookmark. Please try again.')
        );
      }
    },
    [userId, toggleBookmarkLocal, setInteractionError, refreshReader]
  );

  const toggleLike = useCallback(
    async (articleId: string) => {
      const wasLiked = useAppStore.getState().likedIds.includes(articleId);
      toggleLikeLocal(articleId);
      setInteractionError(null);
      if (!userId) return;

      try {
        if (wasLiked) await readerService.unlike(articleId);
        else await readerService.like(articleId);
        // The authoritative counter lives on the article payload.
        queryClient.invalidateQueries({ queryKey: ['articles'] });
        queryClient.invalidateQueries({ queryKey: ['article'] });
        refreshReader();
      } catch (error) {
        const nowLiked = useAppStore.getState().likedIds.includes(articleId);
        if (nowLiked !== wasLiked) toggleLikeLocal(articleId);
        setInteractionError(
          errorMessage(error, 'Could not update your like. Please try again.')
        );
      }
    },
    [userId, toggleLikeLocal, setInteractionError, queryClient, refreshReader]
  );

  const toggleFollowAuthor = useCallback(
    async (authorId: string) => {
      const wasFollowing =
        useAppStore.getState().followedAuthorIds.includes(authorId);
      toggleFollowLocal(authorId);
      setInteractionError(null);
      if (!userId) return;

      try {
        if (wasFollowing) await readerService.unfollowAuthor(authorId);
        else await readerService.followAuthor(authorId);
        queryClient.invalidateQueries({ queryKey: ['author'] });
        queryClient.invalidateQueries({ queryKey: ['authors'] });
        refreshReader();
      } catch (error) {
        const nowFollowing =
          useAppStore.getState().followedAuthorIds.includes(authorId);
        if (nowFollowing !== wasFollowing) toggleFollowLocal(authorId);
        setInteractionError(
          errorMessage(error, 'Could not update your follow. Please try again.')
        );
      }
    },
    [userId, toggleFollowLocal, setInteractionError, queryClient, refreshReader]
  );

  const toggleTopic = useCallback(
    async (topicSlug: string) => {
      const before = useAppStore.getState().followedTopics;
      toggleTopicLocal(topicSlug);
      const after = useAppStore.getState().followedTopics;
      setInteractionError(null);
      if (!userId) return;

      try {
        await readerService.replaceMyTopics(after);
        queryClient.invalidateQueries({ queryKey: readerKeys.myTopics });
        refreshReader();
      } catch (error) {
        useAppStore.setState({ followedTopics: before });
        setInteractionError(
          errorMessage(error, 'Could not update your topics. Please try again.')
        );
      }
    },
    [userId, toggleTopicLocal, setInteractionError, queryClient, refreshReader]
  );

  /** Persist the onboarding selection wholesale. Returns false on failure. */
  const saveTopics = useCallback(
    async (topicSlugs: string[]): Promise<boolean> => {
      const before = useAppStore.getState().followedTopics;
      setFollowedTopicsLocal(topicSlugs);
      setInteractionError(null);
      if (!userId) return true;

      try {
        await readerService.replaceMyTopics(topicSlugs);
        queryClient.invalidateQueries({ queryKey: readerKeys.myTopics });
        refreshReader();
        return true;
      } catch (error) {
        setFollowedTopicsLocal(before);
        setInteractionError(
          errorMessage(error, 'Could not save your interests. Please try again.')
        );
        return false;
      }
    },
    [userId, setFollowedTopicsLocal, setInteractionError, queryClient, refreshReader]
  );

  const clearHistory = useCallback(async () => {
    const before = useAppStore.getState().readingHistory;
    setReadingHistory([]);
    setInteractionError(null);
    if (!userId) return;

    try {
      await readerService.clearReadingHistory();
      refreshReader();
    } catch (error) {
      setReadingHistory(before);
      setInteractionError(
        errorMessage(error, 'Could not clear your reading history. Please try again.')
      );
    }
  }, [userId, setReadingHistory, setInteractionError, refreshReader]);

  return {
    toggleBookmark,
    toggleLike,
    toggleFollowAuthor,
    toggleTopic,
    saveTopics,
    clearHistory,
  };
}

// ------------------------------------------------------------------ progress

const PROGRESS_INTERVAL_MS = 5000;

/**
 * Report reading progress to the store immediately and to the API at most every
 * five seconds, plus once on unmount. Guest sessions stay local-only.
 */
export function useReadingProgress(articleId: string | undefined) {
  const userId = useAppStore((s) => s.user?.id ?? null);
  const recordProgress = useAppStore((s) => s.recordReadingProgress);

  const lastSentAt = useRef(0);
  const pending = useRef<number | null>(null);
  const timer = useRef<number | null>(null);

  const send = useCallback(
    (percent: number) => {
      if (!articleId) return;
      recordProgress(articleId, percent);
      if (!userId) return;
      readerService
        .saveProgress(articleId, {
          progressPercent: percent,
          completed: percent >= 100,
        })
        .catch(() => {
          // Progress is best-effort; the next scroll retries. No banner noise.
        });
    },
    [articleId, userId, recordProgress]
  );

  const flush = useCallback(() => {
    if (pending.current === null) return;
    const percent = pending.current;
    pending.current = null;
    lastSentAt.current = Date.now();
    send(percent);
  }, [send]);

  const report = useCallback(
    (percent: number) => {
      const clamped = Math.min(100, Math.max(0, Math.round(percent)));
      pending.current = clamped;

      const elapsed = Date.now() - lastSentAt.current;
      if (elapsed >= PROGRESS_INTERVAL_MS) {
        flush();
        return;
      }
      if (timer.current === null && articleId) {
        timer.current = window.setTimeout(() => {
          timer.current = null;
          flush();
        }, PROGRESS_INTERVAL_MS - elapsed);
      }
    },
    [articleId, flush]
  );

  useEffect(
    () => () => {
      if (timer.current !== null) {
        window.clearTimeout(timer.current);
        timer.current = null;
      }
      // Send the final position when leaving the article.
      flush();
    },
    [flush]
  );

  return report;
}
