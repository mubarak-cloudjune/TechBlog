import { useEffect } from 'react';
import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { AppErrorBoundary } from '@/components/ui/StateViews';
import { AppRouter } from '@/routes/AppRouter';
import { authService } from '@/services/authService';
import { SESSION_EXPIRED_EVENT } from '@/services/apiClient';
import { useReaderBootstrap } from '@/hooks/useReader';
import { useAppStore } from '@/store/useAppStore';

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

function ReaderSync() {
  // Loads bookmarks, likes, history, topics and follows into the store once the
  // session is authenticated. Renders nothing.
  useReaderBootstrap();
  return null;
}

export default function App() {
  const setUser = useAppStore((s) => s.setUser);
  const setAuthStatus = useAppStore((s) => s.setAuthStatus);
  const signOut = useAppStore((s) => s.signOut);

  // The server session is the only source of truth: on every load we ask
  // `/auth/me` and never trust a profile cached in localStorage.
  useEffect(() => {
    let cancelled = false;

    setAuthStatus('loading');
    authService
      .getCurrentUser()
      .then((user) => {
        if (cancelled) return;
        setUser(user);
      })
      .catch(() => {
        if (cancelled) return;
        setUser(null);
      });

    return () => {
      cancelled = true;
    };
  }, [setAuthStatus, setUser]);

  // Refresh failed for good (revoked or expired session): drop local auth state.
  useEffect(() => {
    const handleExpired = () => {
      signOut();
      queryClient.clear();
    };

    window.addEventListener(SESSION_EXPIRED_EVENT, handleExpired);
    return () => window.removeEventListener(SESSION_EXPIRED_EVENT, handleExpired);
  }, [signOut]);

  return (
    <AppErrorBoundary>
      <QueryClientProvider client={queryClient}>
        <ReaderSync />
        <AppRouter />
      </QueryClientProvider>
    </AppErrorBoundary>
  );
}
