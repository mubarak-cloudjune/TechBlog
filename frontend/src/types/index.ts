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
