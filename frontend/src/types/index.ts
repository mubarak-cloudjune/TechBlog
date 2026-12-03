export type CategorySlug =
  | 'artificial-intelligence'
  | 'generative-ai'
  | 'machine-learning'
  | 'web-development'
  | 'software-engineering'
  | 'python'
  | 'cloud-computing'
  | 'devops'
  | 'cybersecurity'
  | 'emerging-tech';

export type PastelTone = 'blue' | 'lavender' | 'sage' | 'amber' | 'peach' | 'rose';

export interface Category {
  slug: CategorySlug;
  name: string;
  shortName: string;
  description: string;
  articleCount: number;
  tone: PastelTone;
  featuredTags: string[];
}

export interface Author {
  id: string;
  slug: string;
  name: string;
  initials: string;
  role: string;
  affiliation: string;
  bio: string;
  tone: PastelTone;
  articlesCount: number;
  totalReads: string;
  followersCount: number;
  socials: {
    github?: string;
    twitter?: string;
    website?: string;
  };
}

export interface ArticleSection {
  id: string;
  heading: string;
  paragraphs: string[];
  callout?: string;
  codeBlock?: {
    filename: string;
    language: string;
    code: string;
  };
}

export interface Article {
  id: string;
  slug: string;
  title: string;
  subtitle: string;
  excerpt: string;
  category: CategorySlug;
  categoryLabel: string;
  tone: PastelTone;
  tags: string[];
  authorId: string;
  status?: 'draft' | 'in_review' | 'published' | 'archived';
  publishedAt: string;
  readingTimeMinutes: number;
  viewsCount: number;
  likesCount: number;
  featured?: boolean;
  trendingRank?: number;
  trendingDelta?: string;
  coverIllustration: 'neural' | 'distributed' | 'python' | 'cloud' | 'security' | 'web';
  sections: ArticleSection[];
}

export interface ReadingHistoryEntry {
  articleId: string;
  lastReadAt: string;
  progressPercent: number;
  completed: boolean;
}

/** One reading-history row as returned by `GET /users/me/reading-history`. */
export interface ReadingHistoryItem extends ReadingHistoryEntry {
  article: Article;
}

/** A curated interest topic (`GET /topics`). */
export interface Topic {
  id: string;
  slug: string;
  name: string;
  description: string;
  followedAt?: string | null;
}

export interface ReaderDashboardStats {
  bookmarksCount: number;
  likedArticlesCount: number;
  articlesReadCount: number;
  completedArticlesCount: number;
  followedAuthorsCount: number;
  followedTopicsCount: number;
}

/** `GET /users/me/dashboard`. */
export interface ReaderDashboard {
  user: { id: string; name: string; email: string };
  stats: ReaderDashboardStats;
  recentlyRead: ReadingHistoryItem[];
  recentBookmarks: Article[];
  followedAuthors: Author[];
  followedTopics: Topic[];
}

export interface UserProfile {
  id: string;
  name: string;
  email: string;
  initials: string;
  bio: string;
  role: string;
  emailVerified: boolean;
  joinedAt: string;
  newsletterSubscribed: boolean;
}

export interface PaginatedResult<T> {
  items: T[];
  total: number;
  page: number;
  pageSize: number;
  totalPages: number;
}

/** `GET /studio/me` — what the authoring studio may show the caller. */
export interface StudioProfile {
  userId: string;
  role: string;
  canWrite: boolean;
  hasAuthorProfile: boolean;
  authorId?: string | null;
  authorSlug?: string | null;
  authorName?: string | null;
}

/** One scored item from `GET /users/me/recommendations`. */
export interface RecommendedArticle {
  article: Article;
  score: number;
  reasons: string[];
  reasonCodes: string[];
}

export interface RecommendationSignals {
  followedTopics: number;
  followedAuthors: number;
  likedArticles: number;
  bookmarkedArticles: number;
  readArticles: number;
  personalized: boolean;
}

export interface RecommendationFeed extends PaginatedResult<RecommendedArticle> {
  personalized: boolean;
  signals: RecommendationSignals;
}

/** `POST /ai/metadata` — suggestions only; nothing is saved automatically. */
export interface AiMetadataSuggestion {
  title: string;
  subtitle: string;
  excerpt: string;
  seoDescription: string;
  tags: string[];
  category: string | null;
  readingLevel: 'beginner' | 'intermediate' | 'advanced';
  readingTimeMinutes: number | null;
  model: string;
  provider: string;
}

export interface ArticleAiMessage {
  role: 'user' | 'assistant';
  content: string;
}

export interface ArticleAiResponse {
  answer: string;
  sources: string[];
  model: string;
  provider: string;
}

export interface RelatedArticle {
  article: Article;
  score: number;
  reasons: string[];
  reasonCodes: string[];
}

/** Safe account row from `GET /admin/users` (never includes a hash or token). */
export interface AdminUserSummary {
  id: string;
  name: string;
  email: string;
  role: string;
  emailVerified: boolean;
  isActive: boolean;
  joinedAt: string;
}

export type AdminUserPage = PaginatedResult<AdminUserSummary>;

/** `GET /admin/overview` — read-only publication health for editors/admins. */
export interface AdminOverview {
  usersTotal: number;
  usersByRole: Record<string, number>;
  authorsTotal: number;
  articlesTotal: number;
  articlesByStatus: Record<string, number>;
  categoriesTotal: number;
  tagsTotal: number;
  reviewQueue: Article[];
  recentUsers: AdminUserSummary[];
}

/** Taxonomy rows as returned by the management endpoints (slugs are dynamic). */
export interface AdminCategory {
  id: string;
  slug: string;
  name: string;
  description?: string;
  articleCount: number;
  tone?: PastelTone;
}

export interface AdminTag {
  id: string;
  slug: string;
  name: string;
  articleCount: number;
}
