import { apiClient, AUTH_MODE, DATA_MODE } from './apiClient';
import { getInitials } from '@/utils/formatters';
import type { UserProfile } from '@/types';

const wait = (ms = 450) => new Promise((resolve) => setTimeout(resolve, ms));

export interface AuthResponse {
  user: UserProfile;
  modeNotice?: string;
  /** Development-only: the code the backend emailed (never set in production). */
  devCode?: string | null;
}

export interface SessionInfo {
  id: string;
  createdAt: string;
  lastUsedAt: string | null;
  expiresAt: string;
  userAgent: string | null;
}

export interface ProfileUpdate {
  name?: string;
  username?: string;
  bio?: string;
}

const auth = AUTH_MODE === 'api';

/**
 * Authentication service.
 *
 * In `api` mode every credential lives in an HttpOnly cookie owned by the
 * browser — nothing here reads, stores or forwards a token. In `mock` mode the
 * original local demo behaviour is preserved for design work without a backend.
 */
export const authService = {
  async signIn(email: string, password: string): Promise<AuthResponse> {
    if (auth) {
      const { data } = await apiClient.post<{ user: UserProfile }>('/auth/signin', {
        email,
        password,
      });
      return { user: data.user };
    }

    await wait(500);
    if (password.toLowerCase().includes('wrong') || password.length < 8) {
      throw new Error('Invalid credentials. Check your email or password and try again.');
    }
    const namePart = email.split('@')[0]?.replace(/[._-]+/g, ' ') || 'Reader';
    const formattedName = namePart.replace(/\b\w/g, (c) => c.toUpperCase());
    return {
      user: {
        id: 'usr_demo_01',
        name: formattedName,
        email,
        initials: getInitials(formattedName) || 'AJ',
        role: 'reader',
        bio: 'Exploring inference runtimes, distributed consensus, and local-first software.',
        emailVerified: true,
        joinedAt: '2026-09-14',
        newsletterSubscribed: true,
      },
      modeNotice: 'Local Demo Mode: no live auth backend connected.',
    };
  },

  async signUp(name: string, email: string, password: string): Promise<AuthResponse> {
    if (auth) {
      const { data } = await apiClient.post<{ user: UserProfile; devCode?: string | null }>(
        '/auth/signup',
        { name, email, password }
      );
      return { user: data.user, devCode: data.devCode ?? null };
    }

    await wait(550);
    if (email.toLowerCase() === 'taken@aetherjournal.dev') {
      throw new Error('An account with this email already exists. Please sign in instead.');
    }
    return {
      user: {
        id: `usr_${Date.now()}`,
        name,
        email,
        initials: getInitials(name) || 'AJ',
        role: 'reader',
        bio: '',
        emailVerified: false,
        joinedAt: new Date().toISOString().slice(0, 10),
        newsletterSubscribed: true,
      },
      modeNotice: 'Local Demo Mode: account created locally.',
    };
  },

  /** Resolve the session from the HttpOnly cookie. `null` means signed out. */
  async getCurrentUser(): Promise<UserProfile | null> {
    if (!auth) return null;

    try {
      const { data } = await apiClient.get<UserProfile>('/auth/me');
      return data;
    } catch {
      return null;
    }
  },

  /** Revoke the refresh session server-side and drop the cookies. */
  async signOut(): Promise<void> {
    if (!auth) return;
    try {
      await apiClient.post('/auth/logout');
    } catch {
      // Signing out must always succeed from the UI's point of view.
    }
  },

  async signOutEverywhere(): Promise<{ message: string }> {
    if (!auth) return { message: 'Signed out' };
    const { data } = await apiClient.post<{ message: string }>('/auth/logout-all');
    return data;
  },

  async updateProfile(updates: ProfileUpdate): Promise<UserProfile> {
    if (!auth) {
      throw new Error('Profile updates require a connected backend.');
    }
    const { data } = await apiClient.patch<UserProfile>('/users/me', updates);
    return data;
  },

  async requestPasswordReset(email: string): Promise<{ message: string; devCode?: string | null }> {
    if (auth) {
      const { data } = await apiClient.post<{ message: string; devCode?: string | null }>(
        '/auth/forgot-password',
        { email }
      );
      return data;
    }

    await wait(450);
    return {
      message: `Demo Mode: simulated reset dispatch prepared for ${email}.`,
    };
  },

  /** Exchange the emailed OTP for a short-lived reset authorization. */
  async verifyResetOtp(
    email: string,
    code: string
  ): Promise<{ resetToken: string; expiresInMinutes: number }> {
    const { data } = await apiClient.post<{ resetToken: string; expiresInMinutes: number }>(
      '/auth/verify-reset-otp',
      { email, code }
    );
    return data;
  },

  async resetPassword(password: string, resetToken: string): Promise<{ message: string }> {
    const { data } = await apiClient.post<{ message: string }>('/auth/reset-password', {
      password,
      resetToken,
    });
    return data;
  },

  async verifyEmail(email: string, code: string): Promise<{ verified: boolean; message: string }> {
    const { data } = await apiClient.post<{ verified: boolean; message: string }>(
      '/auth/verify-email',
      { email, token: code }
    );
    return data;
  },

  async resendVerification(): Promise<{ message: string; devCode?: string | null }> {
    const { data } = await apiClient.post<{ message: string; devCode?: string | null }>(
      '/auth/resend-verification'
    );
    return data;
  },

  async listSessions(): Promise<SessionInfo[]> {
    if (!auth) return [];
    const { data } = await apiClient.get<{ sessions: SessionInfo[] }>('/users/me/sessions');
    return data.sessions;
  },

  async revokeSession(sessionId: string): Promise<void> {
    await apiClient.delete(`/users/me/sessions/${sessionId}`);
  },

  async subscribeNewsletter(email: string): Promise<{ message: string }> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.post<{ message: string }>('/newsletter/subscribe', { email });
      return data;
    }
    await wait(380);
    return {
      message: `Subscription preference saved locally for ${email}.`,
    };
  },

  async unsubscribeNewsletter(email: string): Promise<{ message: string }> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.post<{ message: string }>(
        '/newsletter/unsubscribe',
        { email }
      );
      return data;
    }
    await wait(300);
    return { message: `Subscription preference removed locally for ${email}.` };
  },

  async submitContactForm(payload: {
    name: string;
    email: string;
    subject: string;
    message: string;
  }): Promise<{ ticketId: string; message: string }> {
    if (DATA_MODE === 'api') {
      const { data } = await apiClient.post<{ ticketId: string; message: string }>(
        '/contact',
        payload
      );
      return data;
    }
    await wait(450);
    const ticketId = `AE-${Math.floor(1000 + Math.random() * 9000)}`;
    return {
      ticketId,
      message: `Demo Mode: editorial inquiry logged locally under reference #${ticketId}.`,
    };
  },
};
