import { apiClient, DATA_MODE } from './apiClient';
import { MOCK_ARTICLES, MOCK_AUTHORS } from './mock/mockData';
import type {
  AiMetadataSuggestion,
  ArticleAiMessage,
  ArticleAiResponse,
  Article,
  ArticleSection,
  Author,
  Category,
  CategorySlug,
  PaginatedResult,
  RecommendationFeed,
  RelatedArticle,
  StudioProfile,
} from '@/types';

export interface ArticleCreateInput {
  title: string;
  subtitle?: string;
  excerpt?: string;
  category: CategorySlug | string;
  tags?: string[];
  sections: ArticleSection[];
  status?: 'draft' | 'in_review';
}

export interface ArticleUpdateInput {
  title?: string;
  subtitle?: string;
  excerpt?: string;
  category?: CategorySlug | string;
  tags?: string[];
  sections?: ArticleSection[];
}

export interface TagItem {
  id: string;
  slug: string;
  name: string;
}

export interface ArticleQueryParams {
  page?: number;
  pageSize?: number;
  category?: CategorySlug | 'all';
  search?: string;
  sort?: 'latest' | 'oldest' | 'popular' | 'most-read';
  authorId?: string;
  tag?: string;
}

const simulateLatency = (ms = 240) => new Promise((resolve) => setTimeout(resolve, ms));

/** The backend spells the read-count ordering `most_viewed`. */
function apiSort(sort: ArticleQueryParams['sort']): string {
  return sort === 'most-read' ? 'most_viewed' : sort ?? 'latest';
}

/** Only the parameters the API actually defines; `all` and empty values are omitted. */
function apiArticleParams(params: ArticleQueryParams) {
  return {
    page: params.page ?? 1,
    pageSize: params.pageSize ?? 12,
    ...(params.category && params.category !== 'all' ? { category: params.category } : {}),
    ...(params.search && params.search.trim() ? { search: params.search.trim() } : {}),
    ...(params.authorId ? { authorId: params.authorId } : {}),
    ...(params.tag ? { tag: params.tag } : {}),
    sort: apiSort(params.sort),
  };
}

export const articleService = {
  async getArticles(params: ArticleQueryParams = {}): Promise<PaginatedResult<Article>> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.get<PaginatedResult<Article>>('/articles', {
        params: apiArticleParams(params),
      });
      return data;
    }

    await simulateLatency(220);
    const {
      page = 1,
      pageSize = 6,
      category = 'all',
      search = '',
      sort = 'latest',
      authorId,
    } = params;

    let filtered = [...MOCK_ARTICLES];

    if (category && category !== 'all') {
      filtered = filtered.filter((a) => a.category === category);
    }
    if (authorId) {
      filtered = filtered.filter((a) => a.authorId === authorId);
    }
    if (search.trim()) {
      const q = search.trim().toLowerCase();
      filtered = filtered.filter(
        (a) =>
          a.title.toLowerCase().includes(q) ||
          a.excerpt.toLowerCase().includes(q) ||
          a.categoryLabel.toLowerCase().includes(q) ||
          a.tags.some((t) => t.toLowerCase().includes(q))
      );
    }

    if (sort === 'popular') {
      filtered.sort((a, b) => b.likesCount - a.likesCount);
    } else if (sort === 'most-read') {
      filtered.sort((a, b) => b.viewsCount - a.viewsCount);
    } else {
      filtered.sort((a, b) => b.publishedAt.localeCompare(a.publishedAt));
    }

    const total = filtered.length;
    const totalPages = Math.max(1, Math.ceil(total / pageSize));
    const safePage = Math.min(Math.max(1, page), totalPages);
    const start = (safePage - 1) * pageSize;

    return {
      items: filtered.slice(start, start + pageSize),
      total,
      page: safePage,
      pageSize,
      totalPages,
    };
  },

  async getArticleBySlug(slug: string): Promise<Article | null> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.get<Article>(`/articles/${slug}`);
      return data;
    }
    await simulateLatency(180);
    return MOCK_ARTICLES.find((a) => a.slug === slug) ?? null;
  },

  async getTrendingArticles(): Promise<Article[]> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.get<Article[]>('/articles/trending');
      return data;
    }
    await simulateLatency(180);
    return [...MOCK_ARTICLES]
      .sort((a, b) => (a.trendingRank ?? 99) - (b.trendingRank ?? 99))
      .slice(0, 6);
  },

  /**
   * Server-side, explainable recommendations.
   *
   * Production uses the deterministic backend scorer (followed topics/authors,
   * likes, bookmarks and reading history). The mock catalogue keeps the original
   * client-side ranking so design work still functions without a backend.
   */
  async getRecommendationFeed(page = 1, pageSize = 12): Promise<RecommendationFeed> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.get<RecommendationFeed>('/users/me/recommendations', {
        params: { page, pageSize },
      });
      return data;
    }

    await simulateLatency(240);
    const items = [...MOCK_ARTICLES]
      .sort((a, b) => b.likesCount - a.likesCount)
      .slice(0, pageSize)
      .map((article, index) => ({
        article,
        score: Math.max(0, 20 - index),
        reasons: ['Selected from the latest published work'],
        reasonCodes: ['fallback'],
      }));

    return {
      items,
      total: MOCK_ARTICLES.length,
      page,
      pageSize,
      totalPages: Math.max(1, Math.ceil(MOCK_ARTICLES.length / pageSize)),
      personalized: false,
      signals: {
        followedTopics: 0,
        followedAuthors: 0,
        likedArticles: 0,
        bookmarkedArticles: 0,
        readArticles: 0,
        personalized: false,
      },
    };
  },

  async getAuthors(): Promise<Author[]> {
    if (DATA_MODE === 'api') {
      // `/authors` is paginated: unwrap the envelope for the existing callers.
      const { data } = await apiClient.get<PaginatedResult<Author>>('/authors', {
        params: { page: 1, pageSize: 50 },
      });
      return data.items;
    }
    await simulateLatency(120);
    return MOCK_AUTHORS;
  },

  async getAuthorBySlug(slug: string): Promise<Author | null> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.get<Author>(`/authors/${slug}`);
      return data;
    }
    await simulateLatency(140);
    return MOCK_AUTHORS.find((a) => a.slug === slug) ?? null;
  },

  async ensureMyAuthorProfile(): Promise<Author> {
    const { data } = await apiClient.post<Author>('/authors/me');
    return data;
  },

  async getCategories(): Promise<Category[]> {
    const { data } = await apiClient.get<{ items: Category[] }>('/categories');
    return data.items;
  },

  async getTags(): Promise<TagItem[]> {
    const { data } = await apiClient.get<{ items: TagItem[] }>('/tags');
    return data.items;
  },

  async getMyArticles(params: { page?: number; pageSize?: number; status?: string } = {}): Promise<PaginatedResult<Article>> {
    const { data } = await apiClient.get<PaginatedResult<Article>>('/articles/mine', {
      params: {
        page: params.page ?? 1,
        pageSize: params.pageSize ?? 20,
        ...(params.status ? { status: params.status } : {}),
      },
    });
    return data;
  },

  async createArticle(payload: ArticleCreateInput): Promise<Article> {
    await this.ensureMyAuthorProfile();
    const { data } = await apiClient.post<Article>('/articles', payload);
    return data;
  },

  async updateArticle(articleId: string, payload: ArticleUpdateInput): Promise<Article> {
    const { data } = await apiClient.patch<Article>(`/articles/${articleId}`, payload);
    return data;
  },

  async submitForReview(articleId: string): Promise<Article> {
    const { data } = await apiClient.post<Article>(`/articles/${articleId}/submit-review`);
    return data;
  },

  async publishArticle(articleId: string): Promise<Article> {
    const { data } = await apiClient.post<Article>(`/articles/${articleId}/publish`);
    return data;
  },

  async archiveArticle(articleId: string): Promise<Article> {
    const { data } = await apiClient.post<Article>(`/articles/${articleId}/archive`);
    return data;
  },

  async deleteArticle(articleId: string): Promise<{ id: string; archived: boolean; status: string | null; message: string }> {
    const { data } = await apiClient.delete<{ id: string; archived: boolean; status: string | null; message: string }>(
      `/articles/${articleId}`
    );
    return data;
  },

  async getStudioProfile(): Promise<StudioProfile> {
    const { data } = await apiClient.get<StudioProfile>('/studio/me');
    return data;
  },

  async getStudioArticles(params: { page?: number; pageSize?: number; status?: string } = {}): Promise<PaginatedResult<Article>> {
    const { data } = await apiClient.get<PaginatedResult<Article>>('/studio/articles', {
      params: {
        page: params.page ?? 1,
        pageSize: params.pageSize ?? 20,
        ...(params.status ? { status: params.status } : {}),
      },
    });
    return data;
  },

  async getStudioArticle(articleId: string): Promise<Article> {
    const { data } = await apiClient.get<Article>(`/studio/articles/${articleId}`);
    return data;
  },

  async suggestMetadata(input: {
    title?: string;
    content: string;
    category?: string;
    tags?: string[];
  }): Promise<AiMetadataSuggestion> {
    const { data } = await apiClient.post<AiMetadataSuggestion>('/ai/metadata', input);
    return data;
  },

  async chatAboutArticle(
    slug: string,
    question: string,
    history: ArticleAiMessage[]
  ): Promise<ArticleAiResponse> {
    const { data } = await apiClient.post<ArticleAiResponse>(`/ai/articles/${slug}/chat`, {
      question,
      history,
    });
    return data;
  },

  async summarizeArticle(
    slug: string,
    style: 'short' | 'key-takeaways' | 'important-concepts'
  ): Promise<ArticleAiResponse> {
    const { data } = await apiClient.post<ArticleAiResponse>(`/ai/articles/${slug}/summarize`, {
      style,
    });
    return data;
  },

  async explainArticle(
    slug: string,
    concept: string,
    level: 'beginner' | 'technical'
  ): Promise<ArticleAiResponse> {
    const { data } = await apiClient.post<ArticleAiResponse>(`/ai/articles/${slug}/explain`, {
      concept,
      level,
    });
    return data;
  },

  async getRelatedArticles(slug: string): Promise<RelatedArticle[]> {
    const { data } = await apiClient.get<RelatedArticle[]>(`/articles/${slug}/related`);
    return data;
  },
};
