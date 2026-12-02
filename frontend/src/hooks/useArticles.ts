import { useQuery } from '@tanstack/react-query';
import { articleService, type ArticleQueryParams } from '@/services/articleService';

export function useArticlesQuery(params: ArticleQueryParams = {}) {
  return useQuery({
    queryKey: ['articles', params],
    queryFn: () => articleService.getArticles(params),
    staleTime: 1000 * 60 * 3,
  });
}

export function useArticleBySlugQuery(slug: string | undefined) {
  return useQuery({
    queryKey: ['article', slug],
    queryFn: () => (slug ? articleService.getArticleBySlug(slug) : Promise.resolve(null)),
    enabled: Boolean(slug),
    staleTime: 1000 * 60 * 5,
  });
}

export function useTrendingArticlesQuery() {
  return useQuery({
    queryKey: ['articles', 'trending'],
    queryFn: () => articleService.getTrendingArticles(),
    staleTime: 1000 * 60 * 3,
  });
}

export function useRecommendedArticlesQuery(
  followedTopics: string[],
  readArticleIds: string[]
) {
  return useQuery({
    queryKey: ['articles', 'recommended', followedTopics, readArticleIds],
    queryFn: () => articleService.getRecommendedArticles(followedTopics, readArticleIds),
    staleTime: 1000 * 60 * 2,
  });
}

export function useAuthorsQuery() {
  return useQuery({
    queryKey: ['authors'],
    queryFn: () => articleService.getAuthors(),
    staleTime: 1000 * 60 * 10,
  });
}

export function useAuthorBySlugQuery(slug: string | undefined) {
  return useQuery({
    queryKey: ['author', slug],
    queryFn: () => (slug ? articleService.getAuthorBySlug(slug) : Promise.resolve(null)),
    enabled: Boolean(slug),
    staleTime: 1000 * 60 * 5,
  });
}
