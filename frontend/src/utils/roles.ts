const WRITING_ROLES = new Set(['author', 'editor', 'admin']);
const EDITORIAL_ROLES = new Set(['editor', 'admin']);

export function canWriteArticles(role: string | undefined): boolean {
  return Boolean(role && WRITING_ROLES.has(role));
}

export function canPublishArticles(role: string | undefined): boolean {
  return Boolean(role && EDITORIAL_ROLES.has(role));
}
