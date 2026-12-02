import { apiClient, DATA_MODE } from './apiClient';
import { MOCK_ARTICLES, MOCK_AUTHORS } from './mock/mockData';
import type { Article, Author, CategorySlug, PaginatedResult } from '@/types';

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

  async getRecommendedArticles(
    followedTopics: string[],
    readArticleIds: string[]
  ): Promise<Article[]> {
    // No ranking endpoint exists (that is a later phase), so scoring stays in
    // the client. In API mode the pool is real published articles, never mock
    // records: a recommendation must always be openable.
    let pool = MOCK_ARTICLES;
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.get<PaginatedResult<Article>>('/articles', {
        params: { page: 1, pageSize: 50, sort: 'most_viewed' },
      });
      pool = data.items;
    } else {
      await simulateLatency(240);
    }

    const readSet = new Set(readArticleIds);
    const readCategories = new Set(
      pool.filter((a) => readSet.has(a.id)).map((a) => a.category)
    );

    const scored = pool.map((article) => {
      let score = 0;
      const matchesTopic = followedTopics.some(
        (t) =>
          article.category.includes(t) ||
          t.includes(article.category) ||
          article.tags.some((tag) => tag.toLowerCase().includes(t.replace('-', ' ')))
      );
      if (matchesTopic) score += 10;
      if (readCategories.has(article.category)) score += 4;
      if (!readSet.has(article.id)) score += 3;
      score += article.likesCount / 1000;
      return { article, score };
    });

    return scored
      .sort((a, b) => b.score - a.score)
      .map((entry) => entry.article)
      .slice(0, 6);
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
};
