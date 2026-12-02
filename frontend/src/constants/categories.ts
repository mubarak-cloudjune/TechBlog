import type { Category, PastelTone } from '@/types';

export const TONE_STYLES: Record<
  PastelTone,
  { badgeBg: string; badgeText: string; surfaceBg: string; border: string; accent: string }
> = {
  blue: {
    badgeBg: 'bg-editorial-blueTint',
    badgeText: 'text-editorial-blueDark',
    surfaceBg: 'bg-[#EBF3FF]',
    border: 'border-[#BFDBFE]',
    accent: '#2563EB',
  },
  lavender: {
    badgeBg: 'bg-editorial-lavenderTint',
    badgeText: 'text-editorial-lavenderInk',
    surfaceBg: 'bg-[#F2EEFF]',
    border: 'border-[#DDD6FE]',
    accent: '#6D28D9',
  },
  sage: {
    badgeBg: 'bg-editorial-sageTint',
    badgeText: 'text-editorial-sageInk',
    surfaceBg: 'bg-[#E8F6F0]',
    border: 'border-[#A7F3D0]',
    accent: '#047857',
  },
  amber: {
    badgeBg: 'bg-editorial-amberTint',
    badgeText: 'text-editorial-amberInk',
    surfaceBg: 'bg-[#FEF8E6]',
    border: 'border-[#FDE68A]',
    accent: '#B45309',
  },
  peach: {
    badgeBg: 'bg-editorial-peachTint',
    badgeText: 'text-editorial-peachInk',
    surfaceBg: 'bg-[#FFF1E6]',
    border: 'border-[#FED7AA]',
    accent: '#C2410C',
  },
  rose: {
    badgeBg: 'bg-editorial-roseTint',
    badgeText: 'text-editorial-roseInk',
    surfaceBg: 'bg-[#FCEEF2]',
    border: 'border-[#FBCFE8]',
    accent: '#BE185D',
  },
};

export const CATEGORIES: Category[] = [
  {
    slug: 'artificial-intelligence',
    name: 'Artificial Intelligence',
    shortName: 'AI',
    description: 'Inference runtimes, reasoning architectures, KV-cache memory systems, and hardware-aware model execution.',
    articleCount: 48,
    tone: 'blue',
    featuredTags: ['Inference', 'Speculative Decoding', 'KV Cache', 'Quantization'],
  },
  {
    slug: 'generative-ai',
    name: 'Generative AI',
    shortName: 'GenAI',
    description: 'Hybrid retrieval-augmented generation, structured grammar decoding, agent orchestration, and evaluation harnesses.',
    articleCount: 42,
    tone: 'lavender',
    featuredTags: ['Hybrid RAG', 'Constrained Decoding', 'Agents', 'Evaluation'],
  },
  {
    slug: 'machine-learning',
    name: 'Machine Learning',
    shortName: 'ML',
    description: 'Parameter-efficient fine-tuning, preference optimization, synthetic data curation, and training stability.',
    articleCount: 36,
    tone: 'amber',
    featuredTags: ['LoRA / SFT', 'DPO', 'Embeddings', 'Optimization'],
  },
  {
    slug: 'web-development',
    name: 'Web Development',
    shortName: 'Web Dev',
    description: 'Modern React architecture, local-first sync engines, browser rendering pipelines, and type-safe state.',
    articleCount: 34,
    tone: 'sage',
    featuredTags: ['React 18', 'Local-First', 'TypeScript', 'Web Performance'],
  },
  {
    slug: 'software-engineering',
    name: 'Software Engineering',
    shortName: 'Systems',
    description: 'Distributed consensus, deterministic simulation testing, storage engines, and resilient API architecture.',
    articleCount: 45,
    tone: 'sage',
    featuredTags: ['Distributed Systems', 'CRDTs', 'Event Sourcing', 'Architecture'],
  },
  {
    slug: 'python',
    name: 'Python',
    shortName: 'Python',
    description: 'Free-threaded Python 3.14, zero-overhead C++/Rust bindings, async workers, and high-throughput data tooling.',
    articleCount: 31,
    tone: 'amber',
    featuredTags: ['Python 3.14', 'nanobind', 'FastAPI', 'AsyncIO'],
  },
  {
    slug: 'cloud-computing',
    name: 'Cloud Computing',
    shortName: 'Cloud',
    description: 'Multi-region replication, WebAssembly edge isolates, GPU cluster scheduling, and cost-efficient topology.',
    articleCount: 28,
    tone: 'peach',
    featuredTags: ['Edge Compute', 'Multi-Region', 'Postgres', 'Wasm'],
  },
  {
    slug: 'devops',
    name: 'DevOps',
    shortName: 'DevOps',
    description: 'eBPF kernel observability, zero-downtime progressive rollouts, reproducible builds, and container runtimes.',
    articleCount: 24,
    tone: 'blue',
    featuredTags: ['eBPF', 'Kubernetes', 'OpenTelemetry', 'CI/CD'],
  },
  {
    slug: 'cybersecurity',
    name: 'Cybersecurity',
    shortName: 'Security',
    description: 'Cryptographic capability tokens, zero-trust service meshes, supply-chain attestation, and agent sandboxing.',
    articleCount: 22,
    tone: 'rose',
    featuredTags: ['Zero Trust', 'Capability Tokens', 'Sandboxing', 'Cryptography'],
  },
  {
    slug: 'emerging-tech',
    name: 'Emerging Tech',
    shortName: 'Emerging',
    description: 'Neuromorphic accelerators, spatial computing runtimes, optical interconnects, and formal verification.',
    articleCount: 19,
    tone: 'lavender',
    featuredTags: ['Formal Methods', 'WebGPU', 'Edge AI', 'Hardware'],
  },
];

export interface OnboardingTopicOption {
  id: string;
  label: string;
  subtitle: string;
  categorySlug: Category['slug'];
  tone: PastelTone;
}

export const ONBOARDING_TOPICS: OnboardingTopicOption[] = [
  { id: 'artificial-intelligence', label: 'Artificial Intelligence', subtitle: 'Foundation models & inference', categorySlug: 'artificial-intelligence', tone: 'blue' },
  { id: 'generative-ai', label: 'Generative AI', subtitle: 'RAG, agents & multimodal', categorySlug: 'generative-ai', tone: 'lavender' },
  { id: 'python', label: 'Python', subtitle: 'Async runtimes & ML tooling', categorySlug: 'python', tone: 'amber' },
  { id: 'react', label: 'React', subtitle: 'Concurrent UI & state patterns', categorySlug: 'web-development', tone: 'blue' },
  { id: 'javascript', label: 'JavaScript & TypeScript', subtitle: 'V8 engines & type systems', categorySlug: 'web-development', tone: 'amber' },
  { id: 'backend-development', label: 'Backend Development', subtitle: 'APIs, queues & storage engines', categorySlug: 'software-engineering', tone: 'sage' },
  { id: 'machine-learning', label: 'Machine Learning', subtitle: 'Fine-tuning & training math', categorySlug: 'machine-learning', tone: 'lavender' },
  { id: 'cloud-computing', label: 'Cloud Computing', subtitle: 'Edge isolates & multi-region', categorySlug: 'cloud-computing', tone: 'peach' },
  { id: 'devops', label: 'DevOps', subtitle: 'eBPF, Kubernetes & telemetry', categorySlug: 'devops', tone: 'blue' },
  { id: 'system-design', label: 'System Design', subtitle: 'Consensus, sharding & scale', categorySlug: 'software-engineering', tone: 'sage' },
  { id: 'cybersecurity', label: 'Cybersecurity', subtitle: 'Zero-trust & cryptography', categorySlug: 'cybersecurity', tone: 'rose' },
  { id: 'emerging-tech', label: 'Emerging Tech', subtitle: 'WebGPU, formal verification & edge', categorySlug: 'emerging-tech', tone: 'peach' },
];
