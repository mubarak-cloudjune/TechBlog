import { create } from 'zustand';
import { persist } from 'zustand/middleware';
import type { ReadingHistoryEntry, UserProfile } from '@/types';
import { getInitials } from '@/utils/formatters';

export type AuthStatus = 'loading' | 'authenticated' | 'anonymous';

interface AppState {
  user: UserProfile | null;
  /** Session bootstrap state: the UI waits for `/auth/me` before trusting `user`. */
  authStatus: AuthStatus;
  pendingEmail: string;
  /** Short-lived password-reset authorization; never persisted. */
  pendingResetToken: string | null;
  /** Development-only hint: the code the backend just emailed. */
  pendingCode: string | null;
  bookmarkedIds: string[];
  likedIds: string[];
  followedTopics: string[];
  followedAuthorIds: string[];
  readingHistory: ReadingHistoryEntry[];
  onboardingCompleted: boolean;
  newsletterEmail: string | null;
  /** Last interaction failure, surfaced as a dismissible banner. */
  interactionError: string | null;
  /** Account whose server reader state is currently loaded. */
  readerHydratedFor: string | null;

  setUser: (user: UserProfile | null) => void;
  setAuthStatus: (status: AuthStatus) => void;
  updateUserProfile: (updates: Partial<UserProfile>) => void;
  setPendingEmail: (email: string) => void;
  setPendingResetToken: (token: string | null) => void;
  setPendingCode: (code: string | null) => void;
  signOut: () => void;

  toggleBookmark: (articleId: string) => void;
  toggleLike: (articleId: string) => void;
  toggleTopic: (topicId: string) => void;
  setFollowedTopics: (topics: string[]) => void;
  toggleFollowAuthor: (authorId: string) => void;

  recordReadingProgress: (articleId: string, progressPercent: number) => void;
  clearReadingHistory: () => void;

  setInteractionError: (message: string | null) => void;
  setBookmarkedIds: (ids: string[]) => void;
  setLikedIds: (ids: string[]) => void;
  setReadingHistory: (entries: ReadingHistoryEntry[]) => void;
  setFollowedAuthorIds: (ids: string[]) => void;
  /** Replace the local reader state with the authenticated user's server state. */
  hydrateReaderState: (state: {
    bookmarkedIds: string[];
    likedIds: string[];
    readingHistory: ReadingHistoryEntry[];
    followedTopics: string[];
    followedAuthorIds: string[];
    userId: string;
  }) => void;
  setOnboardingCompleted: (completed: boolean) => void;
  setNewsletterEmail: (email: string | null) => void;
}

export const useAppStore = create<AppState>()(
  persist(
    (set) => ({
      user: null,
      authStatus: 'loading',
      pendingEmail: 'reader@aetherjournal.dev',
      pendingResetToken: null,
      pendingCode: null,
      bookmarkedIds: ['art-01', 'art-02'],
      likedIds: ['art-01', 'art-03'],
      followedTopics: [
        'artificial-intelligence',
        'generative-ai',
        'python',
        'system-design',
        'cloud-computing',
      ],
      followedAuthorIds: ['elena-lin'],
      readingHistory: [
        {
          articleId: 'art-01',
          lastReadAt: '2026-12-01T14:30:00.000Z',
          progressPercent: 78,
          completed: false,
        },
        {
          articleId: 'art-03',
          lastReadAt: '2026-11-29T19:15:00.000Z',
          progressPercent: 100,
          completed: true,
        },
      ],
      onboardingCompleted: false,
      newsletterEmail: null,
      interactionError: null,
      readerHydratedFor: null,

      setUser: (user) =>
        set({ user, authStatus: user ? 'authenticated' : 'anonymous' }),

      setAuthStatus: (authStatus) => set({ authStatus }),

      updateUserProfile: (updates) =>
        set((state) => {
          if (!state.user) return state;
          const nextName = updates.name ?? state.user.name;
          return {
            user: {
              ...state.user,
              ...updates,
              initials: getInitials(nextName) || state.user.initials,
            },
          };
        }),

      setPendingEmail: (pendingEmail) => set({ pendingEmail }),

      setPendingResetToken: (pendingResetToken) => set({ pendingResetToken }),

      setPendingCode: (pendingCode) => set({ pendingCode }),

      signOut: () =>
        set({
          user: null,
          authStatus: 'anonymous',
          pendingResetToken: null,
          pendingCode: null,
          // Reader state is per-account: never leak one reader's shelf into
          // the next session on a shared machine.
          bookmarkedIds: [],
          likedIds: [],
          followedTopics: [],
          followedAuthorIds: [],
          readingHistory: [],
          interactionError: null,
          readerHydratedFor: null,
        }),

      toggleBookmark: (articleId) =>
        set((state) => ({
          bookmarkedIds: state.bookmarkedIds.includes(articleId)
            ? state.bookmarkedIds.filter((id) => id !== articleId)
            : [articleId, ...state.bookmarkedIds],
        })),

      toggleLike: (articleId) =>
        set((state) => ({
          likedIds: state.likedIds.includes(articleId)
            ? state.likedIds.filter((id) => id !== articleId)
            : [articleId, ...state.likedIds],
        })),

      toggleTopic: (topicId) =>
        set((state) => ({
          followedTopics: state.followedTopics.includes(topicId)
            ? state.followedTopics.filter((id) => id !== topicId)
            : [...state.followedTopics, topicId],
        })),

      setFollowedTopics: (followedTopics) => set({ followedTopics }),

      toggleFollowAuthor: (authorId) =>
        set((state) => ({
          followedAuthorIds: state.followedAuthorIds.includes(authorId)
            ? state.followedAuthorIds.filter((id) => id !== authorId)
            : [...state.followedAuthorIds, authorId],
        })),

      recordReadingProgress: (articleId, progressPercent) =>
        set((state) => {
          const clamped = Math.min(100, Math.max(0, Math.round(progressPercent)));
          const existing = state.readingHistory.find((h) => h.articleId === articleId);
          // Progress is monotonic in the UI so scrolling back up does not
          // visually undo progress; the server keeps its own authoritative value.
          const bestProgress = existing
            ? Math.max(existing.progressPercent, clamped)
            : clamped;
          const updatedEntry: ReadingHistoryEntry = {
            articleId,
            lastReadAt: new Date().toISOString(),
            progressPercent: bestProgress,
            completed: Boolean(existing?.completed) || bestProgress >= 100,
          };
          const others = state.readingHistory.filter((h) => h.articleId !== articleId);
          return { readingHistory: [updatedEntry, ...others].slice(0, 50) };
        }),

      clearReadingHistory: () => set({ readingHistory: [] }),

      setInteractionError: (interactionError) => set({ interactionError }),

      setBookmarkedIds: (bookmarkedIds) => set({ bookmarkedIds }),

      setLikedIds: (likedIds) => set({ likedIds }),

      setReadingHistory: (readingHistory) => set({ readingHistory }),

      setFollowedAuthorIds: (followedAuthorIds) => set({ followedAuthorIds }),

      hydrateReaderState: (state) =>
        set({
          bookmarkedIds: state.bookmarkedIds,
          likedIds: state.likedIds,
          readingHistory: state.readingHistory,
          followedTopics: state.followedTopics,
          followedAuthorIds: state.followedAuthorIds,
          readerHydratedFor: state.userId,
        }),

      setOnboardingCompleted: (onboardingCompleted) => set({ onboardingCompleted }),

      setNewsletterEmail: (newsletterEmail) => set({ newsletterEmail }),
    }),
    {
      name: 'aether-journal-store-v1',
      // Authentication is derived from the server session on every load, so the
      // profile (and any one-time credentials) must not be hydrated from disk.
      partialize: (state) => ({
        pendingEmail: state.pendingEmail,
        bookmarkedIds: state.bookmarkedIds,
        likedIds: state.likedIds,
        followedTopics: state.followedTopics,
        followedAuthorIds: state.followedAuthorIds,
        readingHistory: state.readingHistory,
        onboardingCompleted: state.onboardingCompleted,
        newsletterEmail: state.newsletterEmail,
      }),
    }
  )
);
