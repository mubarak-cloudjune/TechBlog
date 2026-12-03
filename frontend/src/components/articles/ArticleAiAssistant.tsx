import { type FormEvent, useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { MessageCircle, Sparkles } from 'lucide-react';
import { Button } from '@/components/ui/Button';
import { articleService } from '@/services/articleService';
import type { ArticleAiMessage, ArticleAiResponse } from '@/types';

type AiAction =
  | { kind: 'chat'; question: string; history: ArticleAiMessage[] }
  | { kind: 'summary'; style: 'short' | 'key-takeaways' | 'important-concepts' }
  | { kind: 'explain'; concept: string; level: 'beginner' | 'technical' };
type SummaryStyle = 'short' | 'key-takeaways' | 'important-concepts';

interface Props {
  slug: string;
}

export function ArticleAiAssistant({ slug }: Props) {
  const [question, setQuestion] = useState('');
  const [concept, setConcept] = useState('');
  const [level, setLevel] = useState<'beginner' | 'technical'>('beginner');
  const [messages, setMessages] = useState<ArticleAiMessage[]>([]);
  const [answer, setAnswer] = useState<ArticleAiResponse | null>(null);

  const mutation = useMutation({
    mutationFn: (action: AiAction) => {
      if (action.kind === 'chat') {
        return articleService.chatAboutArticle(slug, action.question, action.history);
      }
      if (action.kind === 'summary') {
        return articleService.summarizeArticle(slug, action.style);
      }
      return articleService.explainArticle(slug, action.concept, action.level);
    },
    onSuccess: (result, action) => {
      setAnswer(result);
      if (action.kind === 'chat') {
        const assistantMessage: ArticleAiMessage = {
          role: 'assistant',
          content: result.answer,
        };
        setMessages((current) => [...current, assistantMessage].slice(-8));
        setQuestion('');
      }
    },
  });

  const askQuestion = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) return;
    setAnswer(null);
    const userMessage: ArticleAiMessage = { role: 'user', content: trimmed };
    setMessages((current) => [...current, userMessage].slice(-8));
    mutation.mutate({ kind: 'chat', question: trimmed, history: messages.slice(-8) });
  };

  const runSummary = (style: SummaryStyle) => {
    setAnswer(null);
    mutation.mutate({ kind: 'summary', style });
  };

  const explainConcept = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    if (!concept.trim()) return;
    setAnswer(null);
    mutation.mutate({ kind: 'explain', concept: concept.trim(), level });
  };

  return (
    <section className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-8">
      <div className="flex items-center gap-2">
        <Sparkles className="h-5 w-5 text-editorial-blue" />
        <h2 className="font-serif text-2xl font-semibold text-ink-primary">Article AI assistant</h2>
      </div>
      <p className="mt-2 text-sm text-ink-secondary">
        Ask about this article, request a summary, or get a simpler explanation. Responses are AI-generated
        and grounded in the article text.
      </p>

      <form className="mt-5 flex flex-col gap-3 sm:flex-row" onSubmit={askQuestion}>
        <label className="sr-only" htmlFor="article-ai-question">Ask a question about this article</label>
        <input
          id="article-ai-question"
          value={question}
          onChange={(event) => setQuestion(event.target.value)}
          maxLength={2000}
          placeholder="Ask a question about this article..."
          className="min-w-0 flex-1 rounded-xl border border-stone-border px-4 py-2.5 text-sm outline-none focus:border-editorial-blue"
        />
        <Button type="submit" isLoading={mutation.isPending} leftIcon={<MessageCircle className="h-4 w-4" />}>
          Ask
        </Button>
      </form>

      <div className="mt-3 flex flex-wrap gap-2">
        <Button variant="secondary" size="sm" isLoading={mutation.isPending} onClick={() => runSummary('short')}>
          Short summary
        </Button>
        <Button
          variant="secondary"
          size="sm"
          isLoading={mutation.isPending}
          onClick={() => runSummary('key-takeaways')}
        >
          Key takeaways
        </Button>
      </div>

      <form className="mt-4 flex flex-col gap-2 sm:flex-row" onSubmit={explainConcept}>
        <label className="sr-only" htmlFor="article-ai-concept">Concept to explain</label>
        <input
          id="article-ai-concept"
          value={concept}
          onChange={(event) => setConcept(event.target.value)}
          maxLength={300}
          placeholder="Explain a concept from the article..."
          className="min-w-0 flex-1 rounded-xl border border-stone-border px-4 py-2.5 text-sm outline-none focus:border-editorial-blue"
        />
        <select
          aria-label="Explanation level"
          value={level}
          onChange={(event) => setLevel(event.target.value as 'beginner' | 'technical')}
          className="rounded-xl border border-stone-border bg-white px-3 py-2.5 text-sm"
        >
          <option value="beginner">Beginner</option>
          <option value="technical">Technical</option>
        </select>
        <Button type="submit" variant="secondary" isLoading={mutation.isPending}>Explain</Button>
      </form>

      {mutation.isError && (
        <p role="alert" className="mt-4 rounded-xl bg-[#FEF2F2] px-4 py-3 text-sm text-[#B91C1C]">
          {mutation.error.message}
        </p>
      )}

      {messages.length > 0 && (
        <div className="mt-5 space-y-3 border-t border-stone-border pt-4">
          {messages.map((message, index) => (
            <p key={`${index}-${message.role}`} className="text-sm leading-relaxed text-ink-secondary">
              <strong className="text-ink-primary">{message.role === 'user' ? 'You' : 'Assistant'}:</strong>{' '}
              {message.content}
            </p>
          ))}
        </div>
      )}
      {answer && (
        <div role="status" className="mt-5 rounded-2xl bg-canvas-subtle p-4">
          <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink-primary">{answer.answer}</p>
          <p className="mt-3 text-xs text-ink-muted">AI-generated · {answer.provider} · {answer.model}</p>
          {answer.sources.length > 0 && (
            <p className="mt-1 text-xs text-ink-muted">Sources: {answer.sources.join(', ')}</p>
          )}
        </div>
      )}
    </section>
  );
}
