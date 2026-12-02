import { apiClient } from './apiClient';
import type {
  Article,
  Author,
  PaginatedResult,
  ReaderDashboard,
  ReadingHistoryItem,
  Topic,
} from '@/types';

/**
 * Reader interaction API.
 *
 * Every call relies on the HttpOnly session cookie; nothing here stores or
 * forwards a token. The shared `apiClient` keeps `withCredentials`, the CSRF
 * header and the refresh-and-retry behaviour for all of these requests.
 */

export interface LikeState {
  articleId: string;
  liked: boolean;
  likesCount: number;
}

export interface FollowState {
  authorId: string;
  following: boolean;
  followersCount: number;
}

export interface ReadingProgressBody {
  progressPercent: number;
  completed?: boolean;
}

export const readerService = {
  // ------------------------------------------------------------- bookmarks
  async getBookmarks(pageSize = 50): Promise<PaginatedResult<Article>> {
    const { data } = await apiClient.get<PaginatedResult<Article>>('/users/me/bookmarks', {
      params: { page: 1, pageSize },
    });
    return data;
  },

  async addBookmark(articleId: string): Promise<void> {
    await apiClient.post(`/articles/${articleId}/bookmark`);
  },

  async removeBookmark(articleId: string): Promise<void> {
    await apiClient.delete(`/articles/${articleId}/bookmark`);
  },

  // ----------------------------------------------------------------- likes
  async getLikedArticles(pageSize = 50): Promise<PaginatedResult<Article>> {
    const { data } = await apiClient.get<PaginatedResult<Article>>('/users/me/likes', {
      params: { page: 1, pageSize },
    });
    return data;
  },

  async like(articleId: string): Promise<LikeState> {
    const { data } = await apiClient.post<LikeState>(`/articles/${articleId}/like`);
    return data;
  },

  async unlike(articleId: string): Promise<LikeState> {
    const { data } = await apiClient.delete<LikeState>(`/articles/${articleId}/like`);
    return data;
  },

  async getLikeStatus(articleId: string): Promise<LikeState> {
    const { data } = await apiClient.get<LikeState>(
      `/articles/${articleId}/like-status`
    );
    return data;
  },

  // -------------------------------------------------------- reading history
  async getReadingHistory(pageSize = 50): Promise<PaginatedResult<ReadingHistoryItem>> {
    const { data } = await apiClient.get<PaginatedResult<ReadingHistoryItem>>(
      '/users/me/reading-history',
      { params: { page: 1, pageSize } }
    );
    return data;
  },

  async saveProgress(articleId: string, body: ReadingProgressBody): Promise<void> {
    await apiClient.put(`/users/me/reading-history/${articleId}`, body);
  },

  async clearReadingHistory(): Promise<void> {
    await apiClient.delete('/users/me/reading-history');
  },

  // ---------------------------------------------------------------- topics
  async getTopics(): Promise<Topic[]> {
    const { data } = await apiClient.get<{ items: Topic[] }>('/topics');
    return data.items;
  },

  async getMyTopics(): Promise<Topic[]> {
    const { data } = await apiClient.get<{ items: Topic[] }>('/users/me/topics');
    return data.items;
  },

  /** The onboarding screen speaks slugs, which the API accepts directly. */
  async replaceMyTopics(topicSlugs: string[]): Promise<Topic[]> {
    const { data } = await apiClient.put<{ items: Topic[] }>('/users/me/topics', {
      topicSlugs,
    });
    return data.items;
  },

  // -------------------------------------------------------------- following
  async followAuthor(authorId: string): Promise<FollowState> {
    const { data } = await apiClient.post<FollowState>(`/authors/${authorId}/follow`);
    return data;
  },

  async unfollowAuthor(authorId: string): Promise<FollowState> {
    const { data } = await apiClient.delete<FollowState>(`/authors/${authorId}/follow`);
    return data;
  },

  async getFollowStatus(authorId: string): Promise<FollowState> {
    const { data } = await apiClient.get<FollowState>(
      `/authors/${authorId}/follow-status`
    );
    return data;
  },

  async getFollowedAuthors(): Promise<Author[]> {
    const { data } = await apiClient.get<{ items: Author[] }>(
      '/users/me/followed-authors'
    );
    return data.items;
  },

  // ------------------------------------------------------------- dashboard
  async getDashboard(): Promise<ReaderDashboard> {
    const { data } = await apiClient.get<ReaderDashboard>('/users/me/dashboard');
    return data;
  },
};
