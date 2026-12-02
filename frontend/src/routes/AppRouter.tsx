import { lazy, Suspense } from 'react';
import { BrowserRouter, Route, Routes } from 'react-router-dom';
import { MainLayout } from '@/layouts/MainLayout';
import { AuthLayout } from '@/layouts/AuthLayout';
import { ArticleGridSkeleton } from '@/components/ui/StateViews';

const HomePage = lazy(() => import('@/pages/HomePage'));
const ExplorePage = lazy(() => import('@/pages/ExplorePage'));
const ArticleDetailsPage = lazy(() => import('@/pages/ArticleDetailsPage'));
const CategoriesPage = lazy(() => import('@/pages/CategoriesPage'));
const SearchResultsPage = lazy(() => import('@/pages/SearchResultsPage'));
const TrendingPage = lazy(() => import('@/pages/TrendingPage'));
const RecommendedPage = lazy(() => import('@/pages/RecommendedPage'));
const AuthorProfilePage = lazy(() => import('@/pages/AuthorProfilePage'));
const AboutPage = lazy(() => import('@/pages/AboutPage'));
const ContactPage = lazy(() => import('@/pages/ContactPage'));
const OnboardingInterestsPage = lazy(() => import('@/pages/OnboardingInterestsPage'));
const OnboardingSuccessPage = lazy(() => import('@/pages/OnboardingSuccessPage'));
const DashboardPage = lazy(() => import('@/pages/DashboardPage'));
const StudioPage = lazy(() => import('@/pages/StudioPage'));
const AdminPage = lazy(() => import('@/pages/AdminPage'));
const ArticleEditorPage = lazy(() => import('@/pages/ArticleEditorPage'));
const SignInPage = lazy(() => import('@/pages/auth/SignInPage'));
const SignUpPage = lazy(() => import('@/pages/auth/SignUpPage'));
const ForgotPasswordPage = lazy(() => import('@/pages/auth/ForgotPasswordPage'));
const EmailVerificationPage = lazy(() => import('@/pages/auth/EmailVerificationPage'));
const OtpVerificationPage = lazy(() => import('@/pages/auth/OtpVerificationPage'));
const ResetPasswordPage = lazy(() => import('@/pages/auth/ResetPasswordPage'));
const PasswordResetSuccessPage = lazy(() => import('@/pages/auth/PasswordResetSuccessPage'));
const AccountVerifiedSuccessPage = lazy(() => import('@/pages/auth/AccountVerifiedSuccessPage'));
const ServerErrorPage = lazy(() => import('@/pages/ServerErrorPage'));
const NotFoundPage = lazy(() => import('@/pages/NotFoundPage'));

export function AppRouter() {
  return (
    <BrowserRouter>
      <Suspense fallback={<div className="mx-auto max-w-7xl p-8"><ArticleGridSkeleton count={3} /></div>}>
        <Routes>
          <Route element={<MainLayout />}>
            <Route path="/" element={<HomePage />} />
            <Route path="/explore" element={<ExplorePage />} />
            <Route path="/article/:slug" element={<ArticleDetailsPage />} />
            <Route path="/categories" element={<CategoriesPage />} />
            <Route path="/categories/:slug" element={<CategoriesPage />} />
            <Route path="/search" element={<SearchResultsPage />} />
            <Route path="/trending" element={<TrendingPage />} />
            <Route path="/recommended" element={<RecommendedPage />} />
            <Route path="/authors/:slug" element={<AuthorProfilePage />} />
            <Route path="/about" element={<AboutPage />} />
            <Route path="/contact" element={<ContactPage />} />
            <Route path="/onboarding/interests" element={<OnboardingInterestsPage />} />
            <Route path="/onboarding/success" element={<OnboardingSuccessPage />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/studio" element={<StudioPage />} />
            <Route path="/studio/new" element={<ArticleEditorPage />} />
            <Route path="/studio/:id" element={<ArticleEditorPage />} />
            <Route path="/admin" element={<AdminPage />} />
            {/* Legacy authoring links kept working. */}
            <Route path="/write" element={<ArticleEditorPage />} />
            <Route path="/articles/:slug/edit" element={<ArticleEditorPage />} />
            <Route path="/500" element={<ServerErrorPage />} />
            <Route path="*" element={<NotFoundPage />} />
          </Route>

          <Route path="/auth" element={<AuthLayout />}>
            <Route path="signin" element={<SignInPage />} />
            <Route path="signup" element={<SignUpPage />} />
            <Route path="forgot-password" element={<ForgotPasswordPage />} />
            <Route path="verify-email" element={<EmailVerificationPage />} />
            <Route path="verify-otp" element={<OtpVerificationPage />} />
            <Route path="reset-password" element={<ResetPasswordPage />} />
            <Route path="reset-success" element={<PasswordResetSuccessPage />} />
            <Route path="verified" element={<AccountVerifiedSuccessPage />} />
          </Route>
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}
