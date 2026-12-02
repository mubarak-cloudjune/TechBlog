import axios, { AxiosError, type AxiosRequestConfig } from 'axios';

/**
 * Article/content data still comes from the bundled mock catalogue (Phase 3 owns
 * `/articles`), while authentication talks to the live backend. Keeping the two
 * switches separate is what lets the app run against a Phase 2 backend without
 * the article screens 404-ing.
 */
export const DATA_MODE: 'mock' | 'api' =
  import.meta.env.VITE_DATA_MODE === 'api' ? 'api' : 'mock';

export const AUTH_MODE: 'mock' | 'api' =
  import.meta.env.VITE_AUTH_MODE === 'api' || import.meta.env.VITE_DATA_MODE === 'api'
    ? 'api'
    : 'mock';

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000/api/v1';

const CSRF_COOKIE_NAME = 'aether_csrf_token';
const CSRF_HEADER_NAME = 'X-CSRF-Token';
const UNSAFE_METHODS = new Set(['post', 'put', 'patch', 'delete']);

/** Endpoints that must never trigger the refresh-and-retry interceptor. */
const REFRESH_EXEMPT = [
  '/auth/csrf',
  '/auth/signin',
  '/auth/signup',
  '/auth/refresh',
  '/auth/logout',
  '/auth/logout-all',
  '/auth/forgot-password',
  '/auth/verify-reset-otp',
  '/auth/reset-password',
  '/auth/verify-email',
];

export interface ApiErrorBody {
  message?: string;
  error?: { code?: string; message?: string; details?: unknown };
}

export class ApiError extends Error {
  readonly status?: number;
  readonly code?: string;
  readonly details?: unknown;

  constructor(message: string, options: { status?: number; code?: string; details?: unknown } = {}) {
    super(message);
    this.name = 'ApiError';
    this.status = options.status;
    this.code = options.code;
    this.details = options.details;
  }
}

export const SESSION_EXPIRED_EVENT = 'aether:session-expired';

export const apiClient = axios.create({
  baseURL: API_BASE_URL,
  // HttpOnly cookies are the only credential: the browser must send them.
  withCredentials: true,
  timeout: 12000,
  headers: {
    'Content-Type': 'application/json',
    Accept: 'application/json',
  },
});

function readCookie(name: string): string | null {
  const entry = document.cookie
    .split('; ')
    .find((row) => row.startsWith(`${name}=`));
  if (!entry) return null;
  return decodeURIComponent(entry.slice(name.length + 1));
}

let csrfRequest: Promise<string> | null = null;

/**
 * Return the CSRF token, fetching it once if the cookie is missing.
 *
 * The token is intentionally *not* stored in memory beyond the cookie: the
 * browser owns it, and `aether_csrf_token` is the single source of truth (it is
 * rotated on every sign-in and refresh).
 */
export async function ensureCsrfToken(): Promise<string> {
  const existing = readCookie(CSRF_COOKIE_NAME);
  if (existing) return existing;

  if (!csrfRequest) {
    csrfRequest = axios
      .get<{ csrfToken: string }>(`${API_BASE_URL}/auth/csrf`, { withCredentials: true })
      .then((response) => response.data.csrfToken)
      .finally(() => {
        csrfRequest = null;
      });
  }

  return csrfRequest;
}

apiClient.interceptors.request.use(async (config) => {
  const method = (config.method || 'get').toLowerCase();

  if (UNSAFE_METHODS.has(method)) {
    const token = await ensureCsrfToken();
    config.headers.set(CSRF_HEADER_NAME, token);
  }

  return config;
});

interface RetriableRequestConfig extends AxiosRequestConfig {
  _authRetried?: boolean;
}

let refreshRequest: Promise<void> | null = null;

/**
 * One shared refresh promise: a burst of parallel 401s triggers a single
 * rotation, because rotating twice would invalidate the first new token.
 */
function refreshSession(): Promise<void> {
  if (!refreshRequest) {
    refreshRequest = apiClient
      .post('/auth/refresh')
      .then(() => undefined)
      .catch((error: unknown) => {
        throw error;
      })
      .finally(() => {
        refreshRequest = null;
      });
  }

  return refreshRequest;
}

function notifySessionExpired(): void {
  window.dispatchEvent(new CustomEvent(SESSION_EXPIRED_EVENT));
}

function normalizeError(error: AxiosError<ApiErrorBody>): ApiError {
  const body = error.response?.data;
  const message =
    body?.error?.message ||
    body?.message ||
    error.message ||
    'An unexpected network error occurred while communicating with the server.';

  return new ApiError(message, {
    status: error.response?.status,
    code: body?.error?.code,
    details: body?.error?.details,
  });
}

apiClient.interceptors.response.use(
  (response) => response,
  async (error: AxiosError<ApiErrorBody>) => {
    const config = error.config as RetriableRequestConfig | undefined;
    const status = error.response?.status;
    const url = config?.url ?? '';
    const exempt = REFRESH_EXEMPT.some((path) => url.includes(path));

    // Refresh once, then replay the original request with the rotated cookies.
    if (status === 401 && config && !config._authRetried && !exempt) {
      config._authRetried = true;

      try {
        await refreshSession();
        return await apiClient.request(config);
      } catch {
        notifySessionExpired();
      }
    }

    throw normalizeError(error);
  }
);

/** Test/debug helper: the token the browser currently holds, if any. */
export function currentCsrfToken(): string | null {
  return readCookie(CSRF_COOKIE_NAME);
}
