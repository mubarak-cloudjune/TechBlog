import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Check, Sparkles } from 'lucide-react';
import { ONBOARDING_TOPICS, TONE_STYLES } from '@/constants/categories';
import { useReaderActions } from '@/hooks/useReader';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { cn } from '@/utils/formatters';

export default function OnboardingInterestsPage() {
  useDocumentTitle('Select Your Engineering Interests');
  const navigate = useNavigate();
  const initialTopics = useAppStore((s) => s.followedTopics);
  const setOnboardingCompleted = useAppStore((s) => s.setOnboardingCompleted);
  const { saveTopics } = useReaderActions();

  const [selected, setSelected] = useState<string[]>(initialTopics);
  const [saving, setSaving] = useState(false);

  const toggle = (id: string) => {
    setSelected((prev) => (prev.includes(id) ? prev.filter((item) => item !== id) : [...prev, id]));
  };

  const handleContinue = async () => {
    const choices =
      selected.length > 0
        ? selected
        : ['artificial-intelligence', 'python', 'system-design'];
    setSaving(true);
    const saved = await saveTopics(choices);
    setSaving(false);
    if (!saved) return; // MainLayout surfaces the error banner; stay on the step.
    setOnboardingCompleted(true);
    navigate('/onboarding/success');
  };

  const handleSkip = () => {
    setOnboardingCompleted(true);
    navigate('/recommended');
  };

  return (
    <div className="mx-auto max-w-5xl space-y-8">
      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-editorial sm:p-10">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <Badge tone="lavender">
            <Sparkles className="h-3.5 w-3.5" />
            Step 2 of 3 · Personalize Reading Room
          </Badge>
          <span className="text-xs font-semibold text-ink-muted">
            {selected.length} {selected.length === 1 ? 'topic' : 'topics'} selected (3+ recommended)
          </span>
        </div>

        <h1 className="mt-4 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
          What do you build and research?
        </h1>
        <p className="mt-2 max-w-2xl text-sm leading-relaxed text-ink-secondary">
          Select three or more engineering disciplines to calibrate your Recommended For You stream and weekly Sunday digest.
        </p>

        <div className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {ONBOARDING_TOPICS.map((topic) => {
            const isSelected = selected.includes(topic.id);
            const tone = TONE_STYLES[topic.tone];

            return (
              <button
                key={topic.id}
                type="button"
                onClick={() => toggle(topic.id)}
                aria-pressed={isSelected}
                className={cn(
                  'flex items-start justify-between gap-3 rounded-2xl border p-4 text-left transition-all',
                  isSelected
                    ? 'border-editorial-blue bg-editorial-blueTint/40 ring-2 ring-editorial-blueTint'
                    : 'border-stone-border bg-white hover:border-stone-input hover:bg-canvas'
                )}
              >
                <div>
                  <span className={cn('inline-block rounded-md px-2 py-0.5 text-[10px] font-bold uppercase', tone.badgeBg, tone.badgeText)}>
                    {topic.categorySlug.replace('-', ' ')}
                  </span>
                  <p className="mt-2 font-serif text-lg font-semibold text-ink-primary">
                    {topic.label}
                  </p>
                  <p className="mt-0.5 text-xs text-ink-secondary">{topic.subtitle}</p>
                </div>

                <span
                  className={cn(
                    'flex h-6 w-6 shrink-0 items-center justify-center rounded-full border transition-colors',
                    isSelected
                      ? 'border-editorial-blue bg-editorial-blue text-white'
                      : 'border-stone-input bg-canvas text-transparent'
                  )}
                >
                  <Check className="h-3.5 w-3.5" />
                </span>
              </button>
            );
          })}
        </div>

        <div className="mt-8 flex flex-wrap items-center justify-between gap-4 border-t border-stone-border pt-6">
          <Button variant="ghost" onClick={handleSkip}>
            Skip for now
          </Button>
          <div className="flex items-center gap-3">
            <Button onClick={() => void handleContinue()} isLoading={saving}>
              Save {selected.length} Interests & Continue →
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
