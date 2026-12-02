import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { CheckCircle2, Mail, Sparkles } from 'lucide-react';
import { newsletterSchema, type NewsletterFormValues } from '@/schemas/validation';
import { authService } from '@/services/authService';
import { useAppStore } from '@/store/useAppStore';
import { Button } from '@/components/ui/Button';
import { Badge } from '@/components/ui/Badge';

interface NewsletterBannerProps {
  compact?: boolean;
}

export function NewsletterBanner({ compact = false }: NewsletterBannerProps) {
  const savedEmail = useAppStore((s) => s.newsletterEmail);
  const setNewsletterEmail = useAppStore((s) => s.setNewsletterEmail);
  const [serverNote, setServerNote] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const [unsubscribed, setUnsubscribed] = useState(false);

  const {
    register,
    handleSubmit,
    formState: { errors, isSubmitting },
  } = useForm<NewsletterFormValues>({
    resolver: zodResolver(newsletterSchema),
    defaultValues: { email: savedEmail ?? '' },
  });

  const onSubmit = async (values: NewsletterFormValues) => {
    setSubmitError(null);
    try {
      const res = await authService.subscribeNewsletter(values.email);
      setNewsletterEmail(values.email);
      setServerNote(res.message);
      setUnsubscribed(false);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Subscription failed');
    }
  };

  const onUnsubscribe = async () => {
    if (!savedEmail) return;
    setSubmitError(null);
    try {
      await authService.unsubscribeNewsletter(savedEmail);
      setNewsletterEmail(null);
      setServerNote(null);
      setUnsubscribed(true);
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Unsubscribe failed');
    }
  };

  return (
    <section
      aria-labelledby="newsletter-heading"
      className="rounded-3xl border border-stone-border bg-white p-6 sm:p-10 shadow-editorial"
    >
      <div className="grid items-center gap-8 lg:grid-cols-12">
        <div className={compact ? 'lg:col-span-12' : 'lg:col-span-7'}>
          <Badge tone="blue">
            <Sparkles className="h-3 w-3" />
            Sunday Systems Dispatch
          </Badge>
          <h2
            id="newsletter-heading"
            className="mt-3 font-serif text-2xl font-semibold text-ink-primary sm:text-3xl"
          >
            One deep-dive architectural essay every Sunday.
          </h2>
          <p className="mt-2.5 max-w-xl text-sm leading-relaxed text-ink-secondary">
            Reproducible benchmarks, inference internals, and distributed systems monographs—curated
            without noise, trackers, or sponsored filler.
          </p>
        </div>

        <div className={compact ? 'lg:col-span-12' : 'lg:col-span-5'}>
          {savedEmail && serverNote ? (
            <div
              role="status"
              className="rounded-2xl border border-[#A7F3D0] bg-editorial-sageTint p-4 text-sm text-editorial-sageInk"
            >
              <div className="flex items-center gap-2 font-semibold">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>Subscribed: {savedEmail}</span>
              </div>
              <p className="mt-1 text-xs leading-relaxed text-[#065F46]">{serverNote}</p>
              <button
                type="button"
                onClick={onUnsubscribe}
                className="mt-2 text-xs font-semibold text-[#065F46] underline underline-offset-2 hover:text-editorial-sageInk"
              >
                Unsubscribe from the dispatch
              </button>
            </div>
          ) : unsubscribed ? (
            <div
              role="status"
              className="rounded-2xl border border-stone-border bg-canvas p-4 text-sm text-ink-secondary"
            >
              <div className="flex items-center gap-2 font-semibold text-ink-primary">
                <CheckCircle2 className="h-4 w-4 shrink-0" />
                <span>You have been unsubscribed.</span>
              </div>
              <p className="mt-1 text-xs leading-relaxed">
                You can re-subscribe at any time; we never share your address.
              </p>
            </div>
          ) : (
            <form onSubmit={handleSubmit(onSubmit)} noValidate className="space-y-2.5">
              <div className="flex flex-col gap-2.5 sm:flex-row">
                <div className="relative flex-1">
                  <Mail className="pointer-events-none absolute left-3.5 top-3.5 h-4 w-4 text-ink-muted" />
                  <input
                    type="email"
                    aria-label="Email address for Sunday Systems Dispatch"
                    placeholder="you@domain.com"
                    {...register('email')}
                    className="h-11 w-full rounded-full border border-stone-input bg-canvas pl-10 pr-4 text-sm text-ink-primary placeholder:text-ink-muted focus:border-editorial-blue focus:bg-white focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
                  />
                </div>
                <Button type="submit" isLoading={isSubmitting} className="shrink-0">
                  Subscribe Free
                </Button>
              </div>
              {errors.email && (
                <p role="alert" className="pl-3 text-xs font-medium text-[#DC2626]">
                  {errors.email.message}
                </p>
              )}
              {submitError && (
                <p role="alert" className="pl-3 text-xs font-medium text-[#DC2626]">
                  {submitError}
                </p>
              )}
            </form>
          )}
        </div>
      </div>
    </section>
  );
}
