import { Link } from 'react-router-dom';
import { CheckCircle2, Sparkles } from 'lucide-react';
import { ONBOARDING_TOPICS } from '@/constants/categories';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { useAppStore } from '@/store/useAppStore';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';

export default function OnboardingSuccessPage() {
  useDocumentTitle('Reading Room Calibrated');
  const followedTopics = useAppStore((s) => s.followedTopics);
  const topicLabels = ONBOARDING_TOPICS.filter((t) => followedTopics.includes(t.id)).map((t) => t.label);

  return (
    <div className="mx-auto max-w-2xl">
      <div className="rounded-3xl border border-stone-border bg-white p-8 text-center shadow-editorial sm:p-12">
        <div className="mx-auto flex h-16 w-16 items-center justify-center rounded-3xl bg-editorial-sageTint text-editorial-sageInk">
          <CheckCircle2 className="h-8 w-8" />
        </div>

        <div className="mt-5">
          <Badge tone="sage">Step 3 of 3 · Calibration Complete</Badge>
        </div>

        <h1 className="mt-4 font-serif text-3xl font-semibold text-ink-primary sm:text-4xl">
          Your Tech Blog reading stream is ready.
        </h1>
        <p className="mt-3 text-sm leading-relaxed text-ink-secondary">
          We prioritized monographs, code walkthroughs, and benchmarks across your{' '}
          <strong className="text-ink-primary">{followedTopics.length} selected topics</strong>.
        </p>

        {topicLabels.length > 0 && (
          <div className="mt-6 flex flex-wrap justify-center gap-2">
            {topicLabels.map((label) => (
              <span
                key={label}
                className="rounded-full border border-[#BFDBFE] bg-editorial-blueTint px-3.5 py-1 text-xs font-semibold text-editorial-blueDark"
              >
                ✓ {label}
              </span>
            ))}
          </div>
        )}

        <div className="mt-8 flex flex-wrap items-center justify-center gap-3">
          <Link to="/recommended">
            <Button size="lg" leftIcon={<Sparkles className="h-4 w-4" />}>
              Explore Recommended For You
            </Button>
          </Link>
          <Link to="/onboarding/interests">
            <Button variant="secondary" size="lg">
              Adjust Topics
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
}
