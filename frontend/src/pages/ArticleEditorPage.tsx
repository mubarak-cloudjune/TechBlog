import { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { ArrowLeft, Code2, Plus, Send, Save, Sparkles, Trash2 } from 'lucide-react';
import { CATEGORIES } from '@/constants/categories';
import { useArticleBySlugQuery } from '@/hooks/useArticles';
import { useDocumentTitle } from '@/hooks/useDocumentTitle';
import { articleService } from '@/services/articleService';
import { useAppStore } from '@/store/useAppStore';
import type { ArticleSection } from '@/types';
import { Badge } from '@/components/ui/Badge';
import { Button } from '@/components/ui/Button';
import { Input } from '@/components/ui/Input';
import { cn } from '@/utils/formatters';

interface SectionDraft {
  id: string;
  heading: string;
  bodyText: string;
  callout: string;
  showCode: boolean;
  codeFilename: string;
  codeLanguage: string;
  codeContent: string;
}

function emptySection(index: number): SectionDraft {
  return {
    id: `section-${index}`,
    heading: '',
    bodyText: '',
    callout: '',
    showCode: false,
    codeFilename: '',
    codeLanguage: 'python',
    codeContent: '',
  };
}

function toSectionDraft(section: ArticleSection): SectionDraft {
  return {
    id: section.id,
    heading: section.heading,
    bodyText: section.paragraphs.join('\n\n'),
    callout: section.callout ?? '',
    showCode: Boolean(section.codeBlock),
    codeFilename: section.codeBlock?.filename ?? '',
    codeLanguage: section.codeBlock?.language ?? 'python',
    codeContent: section.codeBlock?.code ?? '',
  };
}

function toArticleSections(drafts: SectionDraft[]): ArticleSection[] {
  return drafts.map((draft, idx) => {
    const paragraphs = draft.bodyText
      .split(/\n{2,}/)
      .map((p) => p.trim())
      .filter(Boolean);

    const section: ArticleSection = {
      id: draft.id.trim() || `section-${idx + 1}`,
      heading: draft.heading.trim(),
      paragraphs: paragraphs.length > 0 ? paragraphs : [''],
    };
    if (draft.callout.trim()) {
      section.callout = draft.callout.trim();
    }
    if (draft.showCode && draft.codeContent.trim()) {
      section.codeBlock = {
        filename: draft.codeFilename.trim() || 'example.py',
        language: draft.codeLanguage.trim() || 'python',
        code: draft.codeContent,
      };
    }
    return section;
  });
}

export default function ArticleEditorPage() {
  const { slug, id } = useParams<{ slug?: string; id?: string }>();
  const isEditing = Boolean(slug || id);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const user = useAppStore((s) => s.user);
  const authStatus = useAppStore((s) => s.authStatus);

  useDocumentTitle(isEditing ? 'Edit Article' : 'Write Article');

  const { data: articleBySlug, isLoading: loadingBySlug } = useArticleBySlugQuery(slug);
  const { data: articleById, isLoading: loadingById } = useQuery({
    queryKey: ['studio', 'article', id],
    queryFn: () => articleService.getStudioArticle(id as string),
    enabled: Boolean(id),
  });
  const existingArticle = slug ? articleBySlug : articleById;
  const loadingArticle = slug ? loadingBySlug : loadingById;
  const { data: apiCategories = [] } = useQuery({
    queryKey: ['categories'],
    queryFn: () => articleService.getCategories(),
    staleTime: 1000 * 60 * 10,
  });
  const { data: apiTags = [] } = useQuery({
    queryKey: ['tags'],
    queryFn: () => articleService.getTags(),
    staleTime: 1000 * 60 * 10,
  });

  const categoryOptions = apiCategories.length > 0 ? apiCategories : CATEGORIES;

  const [title, setTitle] = useState('');
  const [subtitle, setSubtitle] = useState('');
  const [excerpt, setExcerpt] = useState('');
  const [category, setCategory] = useState<string>('artificial-intelligence');
  const [selectedTags, setSelectedTags] = useState<string[]>([]);
  const [sections, setSections] = useState<SectionDraft[]>([emptySection(1)]);
  const [saving, setSaving] = useState(false);
  const [suggesting, setSuggesting] = useState(false);
  const [aiNotice, setAiNotice] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [hydratedSlug, setHydratedSlug] = useState<string | null>(null);

  useEffect(() => {
    if (isEditing && existingArticle && hydratedSlug !== existingArticle.slug) {
      setTitle(existingArticle.title);
      setSubtitle(existingArticle.subtitle ?? '');
      setExcerpt(existingArticle.excerpt ?? '');
      setCategory(existingArticle.category);
      setSelectedTags(existingArticle.tags ?? []);
      setSections(
        existingArticle.sections.length > 0
          ? existingArticle.sections.map(toSectionDraft)
          : [emptySection(1)]
      );
      setHydratedSlug(existingArticle.slug);
    }
  }, [isEditing, existingArticle, hydratedSlug]);

  if (authStatus === 'loading' || (isEditing && loadingArticle)) {
    return (
      <div className="mx-auto max-w-4xl rounded-3xl border border-stone-border bg-white p-8 shadow-soft">
        <p className="text-sm text-ink-secondary">Loading editor...</p>
      </div>
    );
  }

  if (!user) {
    return (
      <div className="mx-auto max-w-xl rounded-3xl border border-stone-border bg-white p-8 text-center shadow-soft">
        <h1 className="font-serif text-2xl font-semibold text-ink-primary">Sign in to write</h1>
        <p className="mt-2 text-sm text-ink-secondary">
          Create an account or sign in to draft, edit, and publish technical articles on TechBlog.
        </p>
        <div className="mt-6 flex justify-center gap-3">
          <Link to="/auth/signin">
            <Button>Sign In</Button>
          </Link>
          <Link to="/auth/signup">
            <Button variant="secondary">Create Account</Button>
          </Link>
        </div>
      </div>
    );
  }

  const toggleTag = (tagName: string) => {
    setSelectedTags((prev) =>
      prev.includes(tagName) ? prev.filter((t) => t !== tagName) : [...prev, tagName]
    );
  };

  const updateSection = (index: number, patch: Partial<SectionDraft>) => {
    setSections((prev) => prev.map((sec, i) => (i === index ? { ...sec, ...patch } : sec)));
  };

  const addSection = () => {
    setSections((prev) => [...prev, emptySection(prev.length + 1)]);
  };

  const removeSection = (index: number) => {
    setSections((prev) => (prev.length > 1 ? prev.filter((_, i) => i !== index) : prev));
  };

  const handleSuggestMetadata = async () => {
    setError(null);
    setAiNotice(null);
    const content = sections
      .map((section) =>
        [section.heading, section.bodyText, section.callout].filter(Boolean).join('\n\n')
      )
      .join('\n\n')
      .trim();

    if (content.length < 40) {
      setError('Write at least a short section before asking AI for metadata.');
      return;
    }

    setSuggesting(true);
    try {
      const suggestion = await articleService.suggestMetadata({
        title: title.trim() || undefined,
        content,
        category,
        tags: selectedTags,
      });
      if (suggestion.title) setTitle(suggestion.title);
      if (suggestion.subtitle) setSubtitle(suggestion.subtitle);
      if (suggestion.excerpt) setExcerpt(suggestion.excerpt);
      if (suggestion.category) setCategory(suggestion.category);
      if (suggestion.tags.length > 0) setSelectedTags(suggestion.tags);
      setAiNotice(
        `Suggestions applied (${suggestion.provider} · ${suggestion.model}). ` +
          `Reading level: ${suggestion.readingLevel}` +
          (suggestion.readingTimeMinutes ? ` · ~${suggestion.readingTimeMinutes} min` : '') +
          '. Review every field before saving.'
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : 'AI metadata generation failed.');
    } finally {
      setSuggesting(false);
    }
  };

  const handleSubmit = async (publishNow: boolean) => {
    setError(null);
    if (!title.trim()) {
      setError('Please enter an article title.');
      return;
    }
    const invalidSection = sections.find(
      (s) => !s.heading.trim() || !s.bodyText.trim()
    );
    if (invalidSection) {
      setError('Every section needs both a heading and at least one paragraph.');
      return;
    }

    setSaving(true);
    try {
      const preparedSections = toArticleSections(sections);
      let saved;

      if (isEditing && existingArticle) {
        saved = await articleService.updateArticle(existingArticle.id, {
          title: title.trim(),
          subtitle: subtitle.trim() || undefined,
          excerpt: excerpt.trim() || undefined,
          category,
          tags: selectedTags,
          sections: preparedSections,
        });
      } else {
        saved = await articleService.createArticle({
          title: title.trim(),
          subtitle: subtitle.trim() || undefined,
          excerpt: excerpt.trim() || undefined,
          category,
          tags: selectedTags,
          sections: preparedSections,
          status: 'draft',
        });
      }

      if (publishNow && saved.status !== 'published') {
        saved = await articleService.publishArticle(saved.id);
      }

      await queryClient.invalidateQueries({ queryKey: ['articles'] });
      await queryClient.invalidateQueries({ queryKey: ['my-articles'] });
      await queryClient.invalidateQueries({ queryKey: ['studio'] });
      navigate(saved.status === 'published' ? `/article/${saved.slug}` : '/studio');
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save article.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <Link
          to="/studio"
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-secondary hover:text-editorial-blue"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Studio
        </Link>
        {isEditing && existingArticle?.status && (
          <Badge tone={existingArticle.status === 'published' ? 'sage' : 'amber'}>
            Status: {existingArticle.status}
          </Badge>
        )}
      </div>

      <div className="rounded-3xl border border-stone-border bg-white p-6 shadow-soft sm:p-10">
        <h1 className="font-serif text-3xl font-semibold text-ink-primary">
          {isEditing ? 'Edit Article' : 'Write a Technical Article'}
        </h1>
        <p className="mt-1.5 text-sm text-ink-secondary">
          Compose structured sections with optional callouts and code blocks. Save as a draft or publish immediately.
        </p>

        {error && (
          <div
            role="alert"
            className="mt-5 rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm font-medium text-[#B91C1C]"
          >
            {error}
          </div>
        )}

        {aiNotice && (
          <div
            role="status"
            className="mt-5 rounded-xl border border-[#C7D2FE] bg-editorial-blueTint px-4 py-3 text-sm text-editorial-blueDark"
          >
            {aiNotice}
          </div>
        )}

        <div className="mt-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-stone-border bg-canvas/50 px-4 py-3">
          <div>
            <p className="text-sm font-semibold text-ink-primary">AI metadata assistant</p>
            <p className="text-xs text-ink-secondary">
              Suggests a title, excerpt, SEO description, existing tags and reading level from the draft.
              Nothing is saved or published automatically.
            </p>
          </div>
          <Button
            type="button"
            variant="secondary"
            size="sm"
            isLoading={suggesting}
            onClick={() => void handleSuggestMetadata()}
            leftIcon={<Sparkles className="h-4 w-4" />}
          >
            Suggest Metadata
          </Button>
        </div>

        <div className="mt-6 space-y-6">
          <Input
            label="Title"
            placeholder="e.g., Designing Deterministic RAG Pipelines with PostgreSQL"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
          />

          <Input
            label="Subtitle (optional)"
            placeholder="A concise technical framing for the article"
            value={subtitle}
            onChange={(e) => setSubtitle(e.target.value)}
          />

          <div>
            <label className="mb-1.5 block text-sm font-semibold text-ink-primary">
              Excerpt (optional)
            </label>
            <textarea
              rows={2}
              value={excerpt}
              onChange={(e) => setExcerpt(e.target.value)}
              placeholder="Short 1–2 sentence summary shown on article cards..."
              className="w-full rounded-xl border border-stone-input bg-white px-3.5 py-2.5 text-sm text-ink-primary focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
            />
          </div>

          <div className="grid gap-5 sm:grid-cols-2">
            <div>
              <label className="mb-1.5 block text-sm font-semibold text-ink-primary">
                Category
              </label>
              <select
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="h-11 w-full rounded-xl border border-stone-input bg-white px-3.5 text-sm text-ink-primary focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
              >
                {categoryOptions.map((cat) => (
                  <option key={cat.slug} value={cat.slug}>
                    {cat.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="mb-1.5 block text-sm font-semibold text-ink-primary">
                Tags
              </label>
              <div className="flex flex-wrap gap-1.5">
                {apiTags.length === 0 ? (
                  <span className="text-xs text-ink-muted">No tags available in database.</span>
                ) : (
                  apiTags.map((tag) => {
                    const active = selectedTags.includes(tag.name);
                    return (
                      <button
                        key={tag.id}
                        type="button"
                        onClick={() => toggleTag(tag.name)}
                        className={cn(
                          'rounded-full px-3 py-1 text-xs font-semibold transition-colors',
                          active
                            ? 'bg-editorial-blue text-white'
                            : 'border border-stone-border bg-canvas text-ink-secondary hover:text-ink-primary'
                        )}
                      >
                        {tag.name}
                      </button>
                    );
                  })
                )}
              </div>
            </div>
          </div>

          <div className="space-y-5 border-t border-stone-border pt-6">
            <div className="flex items-center justify-between">
              <h2 className="font-serif text-xl font-semibold text-ink-primary">Article Sections</h2>
              <Button type="button" variant="secondary" size="sm" onClick={addSection} leftIcon={<Plus className="h-4 w-4" />}>
                Add Section
              </Button>
            </div>

            {sections.map((section, idx) => (
              <div
                key={section.id + idx}
                className="space-y-4 rounded-2xl border border-stone-border bg-canvas/50 p-5"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-bold uppercase tracking-wider text-ink-muted">
                    Section {idx + 1}
                  </span>
                  {sections.length > 1 && (
                    <button
                      type="button"
                      onClick={() => removeSection(idx)}
                      className="inline-flex items-center gap-1 text-xs font-semibold text-[#B91C1C] hover:underline"
                    >
                      <Trash2 className="h-3.5 w-3.5" />
                      Remove
                    </button>
                  )}
                </div>

                <Input
                  label="Section Heading"
                  placeholder="e.g., Architecture Overview"
                  value={section.heading}
                  onChange={(e) => updateSection(idx, { heading: e.target.value })}
                />

                <div>
                  <label className="mb-1.5 block text-sm font-semibold text-ink-primary">
                    Paragraphs (separate paragraphs with a blank line)
                  </label>
                  <textarea
                    rows={5}
                    value={section.bodyText}
                    onChange={(e) => updateSection(idx, { bodyText: e.target.value })}
                    placeholder="Write your technical explanation here..."
                    className="w-full rounded-xl border border-stone-input bg-white px-3.5 py-2.5 text-sm text-ink-primary focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
                  />
                </div>

                <Input
                  label="Callout Note (optional)"
                  placeholder="Key insight or warning for readers"
                  value={section.callout}
                  onChange={(e) => updateSection(idx, { callout: e.target.value })}
                />

                <div>
                  <button
                    type="button"
                    onClick={() => updateSection(idx, { showCode: !section.showCode })}
                    className="inline-flex items-center gap-1.5 text-xs font-semibold text-editorial-blue hover:underline"
                  >
                    <Code2 className="h-4 w-4" />
                    {section.showCode ? 'Hide Code Block' : 'Attach Code Block'}
                  </button>

                  {section.showCode && (
                    <div className="mt-3 space-y-3 rounded-xl border border-stone-border bg-white p-4">
                      <div className="grid gap-3 sm:grid-cols-2">
                        <Input
                          label="Filename"
                          placeholder="example.py"
                          value={section.codeFilename}
                          onChange={(e) => updateSection(idx, { codeFilename: e.target.value })}
                        />
                        <Input
                          label="Language"
                          placeholder="python"
                          value={section.codeLanguage}
                          onChange={(e) => updateSection(idx, { codeLanguage: e.target.value })}
                        />
                      </div>
                      <div>
                        <label className="mb-1.5 block text-sm font-semibold text-ink-primary">
                          Code
                        </label>
                        <textarea
                          rows={5}
                          value={section.codeContent}
                          onChange={(e) => updateSection(idx, { codeContent: e.target.value })}
                          placeholder="def hello(): ..."
                          className="w-full rounded-xl border border-stone-input bg-canvas px-3.5 py-2.5 font-mono text-xs text-ink-primary focus:border-editorial-blue focus:outline-none focus:ring-2 focus:ring-editorial-blueTint"
                        />
                      </div>
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>

          <div className="flex flex-wrap items-center justify-end gap-3 border-t border-stone-border pt-6">
            <Button
              type="button"
              variant="secondary"
              isLoading={saving}
              onClick={() => void handleSubmit(false)}
              leftIcon={<Save className="h-4 w-4" />}
            >
              Save Draft
            </Button>
            <Button
              type="button"
              isLoading={saving}
              onClick={() => void handleSubmit(true)}
              leftIcon={<Send className="h-4 w-4" />}
            >
              {existingArticle?.status === 'published' ? 'Save Changes' : 'Save & Publish'}
            </Button>
          </div>
        </div>
      </div>
    </div>
  );
}
