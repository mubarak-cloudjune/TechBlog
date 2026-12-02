import { useState } from 'react';
import { useForm } from 'react-hook-form';
import { zodResolver } from '@hookform/resolvers/zod';
import { CheckCircle2, Mail, MessageSquare, Send } from 'lucide-react';
import { contactSchema, type ContactFormValues } from '@/schemas/validation';
import { authService } from '@/services/authService';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';

export default function ContactPage() {
  useDocumentTitle('Contact Us & Editorial Pitches', 'Reach the Tech Blog editorial desk for article pitches, corrections, or technical feedback.');
  const [ticketResult, setTicketResult] = useState<{ ticketId: string; message: string } | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  const {
    register,
    handleSubmit,
    reset,
    formState: { errors, isSubmitting },
  } = useForm<ContactFormValues>({
    resolver: zodResolver(contactSchema),
  });

  const onSubmit = async (values: ContactFormValues) => {
    setSubmitError(null);
    try {
      const res = await authService.submitContactForm(values);
      setTicketResult(res);
      reset();
    } catch (err) {
      setSubmitError(err instanceof Error ? err.message : 'Could not submit inquiry');
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-10">
        <Badge tone="blue">
          <Mail className="h-3.5 w-3.5" />
          Editorial & Reader Desk
        </Badge>
        <h1 className="mt-3 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
          Contact Us & Pitch a Monograph
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
          Have a deep-dive architectural case study, benchmark correction, or partnership inquiry?
          Send a note directly to our managing editors.
        </p>

        {ticketResult ? (
          <div
            role="status"
            className="mt-8 rounded-2xl border border-[#A7F3D0] bg-editorial-sageTint p-6"
          >
            <div className="flex items-center gap-2.5 font-serif text-xl font-semibold text-editorial-sageInk">
              <CheckCircle2 className="h-6 w-6" />
              <span>Inquiry Logged — Reference #{ticketResult.ticketId}</span>
            </div>
            <p className="mt-2 text-sm text-[#065F46]">{ticketResult.message}</p>
            <div className="mt-5">
              <Button variant="secondary" size="sm" onClick={() => setTicketResult(null)}>
                Send Another Message
              </Button>
            </div>
          </div>
        ) : (
          <form onSubmit={handleSubmit(onSubmit)} noValidate className="mt-8 space-y-5">
            {submitError && (
              <div role="alert" className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] p-3.5 text-xs font-medium text-[#DC2626]">
                {submitError}
              </div>
            )}

            <div className="grid gap-5 sm:grid-cols-2">
              <Input
                label="Full Name"
                placeholder="Dr. Ada Lovelace"
                error={errors.name?.message}
                {...register('name')}
              />
              <Input
                label="Email Address"
                type="email"
                placeholder="ada@analyticalengine.org"
                error={errors.email?.message}
                {...register('email')}
              />
            </div>

            <Input
              label="Subject / Essay Topic"
              placeholder="Pitch: Sub-millisecond Raft Consensus in Rust"
              error={errors.subject?.message}
              {...register('subject')}
            />

            <div>
              <label htmlFor="contact-message" className="mb-1.5 block text-xs font-semibold text-ink-primary">
                Message or Abstract
              </label>
              <textarea
                id="contact-message"
                rows={5}
                placeholder="Include key architectural insights, benchmarks, or questions..."
                {...register('message')}
                className="w-full rounded-xl border border-stone-input bg-white p-3.5 text-sm text-ink-primary placeholder:text-ink-muted focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
              />
              {errors.message && (
                <p role="alert" className="mt-1.5 text-xs font-medium text-[#DC2626]">
                  {errors.message.message}
                </p>
              )}
            </div>

            <Button type="submit" isLoading={isSubmitting} leftIcon={<Send className="h-4 w-4" />}>
              Submit to Editorial Desk
            </Button>
          </form>
        )}
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <div className="rounded-2xl border border-stone-border bg-white p-5">
          <p className="text-xs font-bold uppercase tracking-wider text-ink-muted">Submissions</p>
          <p className="mt-1 font-serif text-lg font-semibold text-ink-primary">editors@techblog.example.com</p>
          <p className="mt-1 text-xs text-ink-secondary">Typical editorial review turnaround: 4 business days.</p>
        </div>
        <div className="rounded-2xl border border-stone-border bg-white p-5">
          <p className="inline-flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-ink-muted">
            <MessageSquare className="h-3.5 w-3.5" />
            Technical Errata
          </p>
          <p className="mt-1 font-serif text-lg font-semibold text-ink-primary">errata@techblog.example.com</p>
          <p className="mt-1 text-xs text-ink-secondary">All benchmark corrections are credited on the published monograph.</p>
        </div>
      </div>
    </div>
  );
}
