import { useState } from 'react';
import { Check, Copy } from 'lucide-react';

interface CodeBlockProps {
  filename: string;
  language: string;
  code: string;
}

export function CodeBlock({ filename, language, code }: CodeBlockProps) {
  const [copied, setCopied] = useState(false);

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(code);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div className="my-7 overflow-hidden rounded-2xl border border-[#DCE3EC] bg-canvas-code shadow-soft">
      <div className="flex items-center justify-between border-b border-[#E2E8F0] bg-[#EEF3F9] px-4 py-2.5">
        <div className="flex items-center gap-2.5">
          <div className="flex items-center gap-1.5" aria-hidden="true">
            <span className="h-2.5 w-2.5 rounded-full bg-[#CBD5E1]" />
            <span className="h-2.5 w-2.5 rounded-full bg-[#CBD5E1]" />
            <span className="h-2.5 w-2.5 rounded-full bg-[#CBD5E1]" />
          </div>
          <span className="font-mono text-xs font-medium text-ink-primary">{filename}</span>
          <span className="rounded-md bg-white px-2 py-0.5 font-mono text-[10px] font-semibold uppercase text-editorial-blue">
            {language}
          </span>
        </div>

        <button
          type="button"
          onClick={handleCopy}
          className="inline-flex items-center gap-1.5 rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-semibold text-ink-secondary transition-colors hover:text-ink-primary focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-editorial-blue"
        >
          {copied ? (
            <>
              <Check className="h-3.5 w-3.5 text-editorial-sageInk" />
              <span className="text-editorial-sageInk">Copied</span>
            </>
          ) : (
            <>
              <Copy className="h-3.5 w-3.5" />
              <span>Copy</span>
            </>
          )}
        </button>
      </div>

      <pre className="overflow-x-auto p-5 font-mono text-[13px] leading-relaxed text-[#1E293B]">
        <code>{code}</code>
      </pre>
    </div>
  );
}
