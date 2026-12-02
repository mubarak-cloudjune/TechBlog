import type { Article, Author } from '@/types';

export const MOCK_AUTHORS: Author[] = [
  {
    id: 'elena-lin',
    slug: 'elena-lin',
    name: 'Dr. Elena Lin',
    initials: 'EL',
    role: 'Principal AI Systems Architect',
    affiliation: 'Editor-in-Chief, AI Systems',
    bio: 'Researching low-latency transformer inference, speculative decoding, and paged KV-cache memory allocators. Former Staff Compiler Engineer.',
    tone: 'blue',
    articlesCount: 42,
    totalReads: '610K',
    followersCount: 19400,
    socials: {
      github: 'https://github.com',
      twitter: 'https://x.com',
      website: 'https://techblog.example.com',
    },
  },
  {
    id: 'marcus-lindqvist',
    slug: 'marcus-lindqvist',
    name: 'Marcus Lindqvist',
    initials: 'ML',
    role: 'Lead Distributed Systems Editor',
    affiliation: 'Systems & Consensus Desk',
    bio: 'Designing deterministic simulation harnesses, CRDT replication engines, and zero-lock event-sourced storage backends.',
    tone: 'sage',
    articlesCount: 35,
    totalReads: '490K',
    followersCount: 15200,
    socials: {
      github: 'https://github.com',
      twitter: 'https://x.com',
    },
  },
  {
    id: 'claire-moreau',
    slug: 'claire-moreau',
    name: 'Claire Moreau',
    initials: 'CM',
    role: 'Senior Generative AI Researcher',
    affiliation: 'Applied Retrieval & Grammars',
    bio: 'Focused on finite-state constrained decoding, hybrid dense-sparse retrieval pipelines, and reproducible LLM evaluation.',
    tone: 'lavender',
    articlesCount: 28,
    totalReads: '385K',
    followersCount: 12800,
    socials: {
      github: 'https://github.com',
      website: 'https://techblog.example.com',
    },
  },
  {
    id: 'priya-nair',
    slug: 'priya-nair',
    name: 'Dr. Priya Nair',
    initials: 'PN',
    role: 'Systems Security & Runtime Fellow',
    affiliation: 'Security & Python Internals',
    bio: 'Building cryptographic capability tokens for autonomous agents and zero-overhead C++/nanobind extensions for Python 3.14.',
    tone: 'rose',
    articlesCount: 31,
    totalReads: '412K',
    followersCount: 14100,
    socials: {
      github: 'https://github.com',
      twitter: 'https://x.com',
    },
  },
  {
    id: 'arjun-mehta',
    slug: 'arjun-mehta',
    name: 'Arjun Mehta',
    initials: 'AM',
    role: 'Cloud & Edge Infrastructure Architect',
    affiliation: 'Cloud, DevOps & Edge Desk',
    bio: 'Exploring WebAssembly sandboxes, eBPF kernel telemetry, and sub-20ms multi-region Postgres replication topologies.',
    tone: 'peach',
    articlesCount: 26,
    totalReads: '340K',
    followersCount: 11300,
    socials: {
      github: 'https://github.com',
    },
  },
];

export const MOCK_ARTICLES: Article[] = [
  {
    id: 'art-01',
    slug: 'speculative-decoding-dynamic-draft-trees',
    title: 'Speculative Decoding with Dynamic Draft Trees: Cutting LLM Latency by 2.8×',
    subtitle: 'How adaptive token tree verification eliminates memory-bandwidth bottlenecks in autoregressive generation without sacrificing exact output distribution.',
    excerpt: 'Autoregressive transformer decoding spends over 85% of wall-clock time streaming weights from HBM. Dynamic draft trees verify multiple candidate continuations in a single target forward pass.',
    category: 'artificial-intelligence',
    categoryLabel: 'Artificial Intelligence',
    tone: 'blue',
    tags: ['Speculative Decoding', 'Inference', 'KV Cache', 'Transformers'],
    authorId: 'elena-lin',
    publishedAt: '2026-12-01',
    readingTimeMinutes: 14,
    viewsCount: 48200,
    likesCount: 1840,
    featured: true,
    trendingRank: 1,
    trendingDelta: '+184%',
    coverIllustration: 'neural',
    sections: [
      {
        id: 'memory-wall',
        heading: '1. The Autoregressive Memory-Bandwidth Wall',
        paragraphs: [
          'During single-sequence autoregressive decoding, a modern 8B-parameter model loads roughly 16 GB of FP16 weights per generated token while performing only a tiny matrix-vector product. Arithmetic intensity sits orders of magnitude below the compute roofline of modern accelerators.',
          'Speculative decoding reframes this bottleneck: a lightweight draft model proposes a tree of candidate continuations, and the full target model scores every node in parallel using a single causal tree-attention mask.',
        ],
        callout: 'Key Benchmark: Across 10,000 coding and reasoning prompts, dynamic depth-4 draft trees achieved a 2.82× wall-clock speedup with bit-identical greedy and nucleus output distributions.',
      },
      {
        id: 'tree-verification',
        heading: '2. Exact Rejection Sampling Across Branching Trees',
        paragraphs: [
          'Unlike linear draft chains where a single rejected token discards the remaining suffix, tree-structured speculation preserves sibling branches. When token k is rejected at depth d, sibling candidates sharing the verified prefix remain valid.',
        ],
        codeBlock: {
          filename: 'speculative_tree.py',
          language: 'python',
          code: `def verify_draft_tree(target_logits, draft_tokens, tree_mask, temperature=0.7):
    """Exact multi-branch rejection sampling preserving target distribution."""
    target_probs = softmax(target_logits / max(temperature, 1e-5), dim=-1)
    accepted_prefix = []
    node = 0

    while node is not None:
        candidates = tree_mask.children(node)
        chosen = rejection_sample_siblings(target_probs[node], draft_tokens, candidates)
        if chosen is None:
            residual = normalize_residual(target_probs[node], candidates)
            accepted_prefix.append(sample_categorical(residual))
            break
        accepted_prefix.append(draft_tokens[chosen])
        node = chosen

    return accepted_prefix`,
        },
      },
      {
        id: 'kv-compaction',
        heading: '3. Sub-Block KV-Cache Compaction',
        paragraphs: [
          'Once the accepted path is finalized, unaccepted tree branches must be evicted without copying surviving key-value tensors. Using indirection page tables with 16-token blocks allows O(1) metadata pointer swaps.',
        ],
      },
    ],
  },
  {
    id: 'art-02',
    slug: 'hybrid-dense-sparse-retrieval-sub-10ms',
    title: 'Hybrid Dense-Sparse Retrieval at Sub-10ms Latency with FAISS and BM25',
    subtitle: 'Combining exact lexical term matching with quantized HNSW dense vectors and reciprocal rank fusion for high-precision enterprise RAG.',
    excerpt: 'Pure vector embeddings routinely miss exact error codes, identifiers, and domain acronyms. Reciprocal Rank Fusion over quantized FAISS and inverted BM25 indexes closes the recall gap.',
    category: 'generative-ai',
    categoryLabel: 'Generative AI',
    tone: 'lavender',
    tags: ['Hybrid RAG', 'FAISS', 'BM25', 'Retrieval'],
    authorId: 'claire-moreau',
    publishedAt: '2026-11-29',
    readingTimeMinutes: 11,
    viewsCount: 39700,
    likesCount: 1520,
    featured: true,
    trendingRank: 2,
    trendingDelta: '+142%',
    coverIllustration: 'neural',
    sections: [
      {
        id: 'lexical-blindspots',
        heading: '1. Why Dense Bi-Encoders Miss Exact Identifiers',
        paragraphs: [
          'Bi-encoder embedding models compress entire paragraphs into a single 768- or 1024-dimensional vector. While ideal for semantic paraphrasing, rare function signatures, SKU codes, and protocol flags frequently collapse into nearby neighborhoods.',
          'Pairing an in-memory BM25 inverted index with scalar-quantized HNSW search ensures both semantic recall and exact lexical precision.',
        ],
        codeBlock: {
          filename: 'hybrid_rrf.py',
          language: 'python',
          code: `def reciprocal_rank_fusion(dense_hits, sparse_hits, k=60, alpha=0.65):
    scores: dict[str, float] = {}
    for rank, doc_id in enumerate(dense_hits, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + alpha * (1.0 / (k + rank))
    for rank, doc_id in enumerate(sparse_hits, start=1):
        scores[doc_id] = scores.get(doc_id, 0.0) + (1.0 - alpha) * (1.0 / (k + rank))
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)`,
        },
      },
      {
        id: 'reranking-budget',
        heading: '2. Latency-Budgeted Cross-Encoder Reranking',
        paragraphs: [
          'Reranking only the top 18 fused candidates with a distilled 4-layer cross-encoder adds just 6.4 ms on CPU while raising nDCG@5 by 14.2 percentage points.',
        ],
      },
    ],
  },
  {
    id: 'art-03',
    slug: 'local-first-sync-engines-crdts-vs-reconciliation',
    title: 'Local-First Sync Engines: CRDTs vs. Central Server Reconciliation',
    subtitle: 'Architectural trade-offs between state-based CRDTs, hybrid logical clocks, and server-authoritative rebase logs for instant UIs.',
    excerpt: 'Sub-millisecond local writes make web applications feel native. Choosing between conflict-free replicated data types and server rebase logs determines storage overhead and schema evolution.',
    category: 'software-engineering',
    categoryLabel: 'Software Engineering',
    tone: 'sage',
    tags: ['Local-First', 'CRDTs', 'Distributed Systems', 'Sync'],
    authorId: 'marcus-lindqvist',
    publishedAt: '2026-11-27',
    readingTimeMinutes: 15,
    viewsCount: 34900,
    likesCount: 1390,
    featured: true,
    trendingRank: 3,
    trendingDelta: '+118%',
    coverIllustration: 'distributed',
    sections: [
      {
        id: 'optimistic-mutations',
        heading: '1. Designing Zero-Latency Mutation Pipelines',
        paragraphs: [
          'Every user interaction commits immediately to an indexed local store while a background sync worker streams compact operation deltas over a multiplexed WebSocket.',
          'When two offline clients edit the same document concurrently, the sync engine must converge deterministically without silent overwrites.',
        ],
        codeBlock: {
          filename: 'hlc_clock.ts',
          language: 'typescript',
          code: `export interface HybridTimestamp {
  wallTime: number;
  logical: number;
  nodeId: string;
}

export function tickHLC(local: HybridTimestamp, physicalNow: number): HybridTimestamp {
  if (physicalNow > local.wallTime) {
    return { wallTime: physicalNow, logical: 0, nodeId: local.nodeId };
  }
  return { wallTime: local.wallTime, logical: local.logical + 1, nodeId: local.nodeId };
}`,
        },
      },
      {
        id: 'tombstone-gc',
        heading: '2. Compaction and Tombstone Garbage Collection',
        paragraphs: [
          'Unbounded operation histories bloat client IndexedDB footprints. Watermark-based epoch compaction safely prunes tombstones once all active replicas acknowledge a causal frontier.',
        ],
      },
    ],
  },
  {
    id: 'art-04',
    slug: 'free-threaded-python-314-sub-interpreters',
    title: 'Free-Threaded Python 3.14 and Zero-Overhead nanobind Extensions',
    subtitle: 'Benchmarking true multi-core parallelism without the GIL and eliminating FFI serialization overhead in scientific pipelines.',
    excerpt: 'With PEP 703 maturing in Python 3.14, CPU-bound preprocessing and custom tensor kernels can saturate all cores inside a single process without multiprocessing IPC.',
    category: 'python',
    categoryLabel: 'Python',
    tone: 'amber',
    tags: ['Python 3.14', 'nanobind', 'Concurrency', 'Performance'],
    authorId: 'priya-nair',
    publishedAt: '2026-11-24',
    readingTimeMinutes: 10,
    viewsCount: 29800,
    likesCount: 1180,
    trendingRank: 4,
    trendingDelta: '+96%',
    coverIllustration: 'python',
    sections: [
      {
        id: 'nogil-runtime',
        heading: '1. Biased Reference Counting & Per-Thread Arenas',
        paragraphs: [
          'Removing the Global Interpreter Lock required redesigning object reference counting so local thread mutations avoid expensive atomic read-modify-write bus locks.',
          'Combined with nanobind C++20 bindings, Python threads can pass zero-copy buffer views directly into SIMD kernels.',
        ],
        codeBlock: {
          filename: 'fast_kernel.cpp',
          language: 'cpp',
          code: `#include <nanobind/nanobind.h>
#include <nanobind/ndarray.h>
namespace nb = nanobind;

void l2_normalize_inplace(nb::ndarray<float, nb::ndim<2>, nb::c_contig> mat) {
    float* ptr = mat.data();
    size_t rows = mat.shape(0), cols = mat.shape(1);
    for (size_t r = 0; r < rows; ++r) {
        float* row = ptr + r * cols;
        float sum = 0.0f;
        for (size_t c = 0; c < cols; ++c) sum += row[c] * row[c];
        float inv = 1.0f / std::sqrt(sum + 1e-12f);
        for (size_t c = 0; c < cols; ++c) row[c] *= inv;
    }
}`,
        },
      },
    ],
  },
  {
    id: 'art-05',
    slug: 'webassembly-isolates-replacing-microvm-cold-starts',
    title: 'WebAssembly Isolates Replacing MicroVM Cold Starts at the Edge',
    subtitle: 'How capability-based Wasmtime pools instantiate isolated tenant sandboxes in under 350 microseconds.',
    excerpt: 'Traditional Firecracker microVMs deliver strong isolation at the cost of 120ms boot times and tens of megabytes per tenant. Pooled Wasm isolates shrink startup latency by 300×.',
    category: 'cloud-computing',
    categoryLabel: 'Cloud Computing',
    tone: 'peach',
    tags: ['WebAssembly', 'Edge Compute', 'Sandboxing', 'Cloud'],
    authorId: 'arjun-mehta',
    publishedAt: '2026-11-21',
    readingTimeMinutes: 12,
    viewsCount: 27400,
    likesCount: 980,
    coverIllustration: 'cloud',
    sections: [
      {
        id: 'copy-on-write',
        heading: '1. Copy-on-Write Linear Memory Snapshots',
        paragraphs: [
          'Pre-initializing language runtimes into a warm linear memory snapshot lets edge workers instantiate fresh tenant sandboxes via mmap copy-on-write pages in 320 microseconds.',
        ],
      },
    ],
  },
  {
    id: 'art-06',
    slug: 'cryptographic-capability-tokens-autonomous-agents',
    title: 'Cryptographic Capability Tokens for Autonomous Enterprise Agents',
    subtitle: 'Replacing broad static API keys with attenuated, time-bounded Macaroons and Biscuit tokens for tool-calling LLMs.',
    excerpt: 'Granting an autonomous agent a monolithic OAuth token violates least privilege. Cryptographic capability tokens let orchestrators attenuate scope per tool invocation without database round-trips.',
    category: 'cybersecurity',
    categoryLabel: 'Cybersecurity',
    tone: 'rose',
    tags: ['Capability Tokens', 'Zero Trust', 'Agent Security', 'Cryptography'],
    authorId: 'priya-nair',
    publishedAt: '2026-11-18',
    readingTimeMinutes: 13,
    viewsCount: 25600,
    likesCount: 1120,
    coverIllustration: 'security',
    sections: [
      {
        id: 'attenuation',
        heading: '1. Offline Third-Party Caveat Attenuation',
        paragraphs: [
          'Unlike static JWTs, Biscuit capability tokens allow any intermediate orchestrator to append cryptographic caveats—such as restricting SQL reads to a single tenant ID and a 30-second TTL—without contacting the identity issuer.',
        ],
      },
    ],
  },
  {
    id: 'art-07',
    slug: 'lora-sft-small-language-models-cpu-inference',
    title: 'Fine-Tuning 2B Language Models with LoRA & SFT for Local CPU Inference',
    subtitle: 'End-to-end dataset curation, rank selection, and Q4_K_M GGUF quantization for deterministic domain assistants.',
    excerpt: 'Well-curated domain datasets of 4,000 examples routinely outperform frontier general models on structured financial and technical extraction when quantized cleanly for llama.cpp.',
    category: 'machine-learning',
    categoryLabel: 'Machine Learning',
    tone: 'amber',
    tags: ['LoRA / SFT', 'Quantization', 'GGUF', 'Local AI'],
    authorId: 'elena-lin',
    publishedAt: '2026-11-15',
    readingTimeMinutes: 13,
    viewsCount: 31200,
    likesCount: 1450,
    coverIllustration: 'neural',
    sections: [
      {
        id: 'rank-alpha',
        heading: '1. Targeting Attention and MLP Projections with Rank 16',
        paragraphs: [
          'Applying LoRA adapters across all linear projections (q, k, v, o, gate, up, down) at rank 16 recovers 98.4% of full fine-tuning accuracy while keeping adapter checkpoints under 48 MB.',
        ],
      },
    ],
  },
  {
    id: 'art-08',
    slug: 'ebpf-kernel-observability-zero-instrumentation',
    title: 'Zero-Instrumentation Service Meshes with eBPF Socket-Level Telemetry',
    subtitle: 'Capturing golden latency histograms, TLS handshakes, and DNS drops directly from Linux kernel tracepoints.',
    excerpt: 'Sidecar proxies add millisecond tail-latency hops and gigabytes of memory overhead per node. eBPF sockops programs observe every L4/L7 flow with less than 0.8% CPU overhead.',
    category: 'devops',
    categoryLabel: 'DevOps',
    tone: 'blue',
    tags: ['eBPF', 'Observability', 'Linux Kernel', 'Kubernetes'],
    authorId: 'arjun-mehta',
    publishedAt: '2026-11-12',
    readingTimeMinutes: 11,
    viewsCount: 22900,
    likesCount: 890,
    coverIllustration: 'cloud',
    sections: [
      {
        id: 'ringbuf',
        heading: '1. Lock-Free Kernel-to-Userspace Ring Buffers',
        paragraphs: [
          'Streaming aggregated flow metrics through BPF_MAP_TYPE_RINGBUF avoids per-CPU memory waste and preserves strict event ordering across container restarts.',
        ],
      },
    ],
  },
  {
    id: 'art-09',
    slug: 'react-rendering-architecture-concurrent-transitions',
    title: 'Predictable React Rendering Architecture: State Boundaries & Transitions',
    subtitle: 'Structuring server state, URL search params, and concurrent transitions so large editorial workspaces stay at 60fps.',
    excerpt: 'Most React performance regressions stem from colocating fast-changing input state high in the component tree. Clean state isolation eliminates cascading re-renders without manual memo clutter.',
    category: 'web-development',
    categoryLabel: 'Web Development',
    tone: 'sage',
    tags: ['React 18', 'TypeScript', 'Architecture', 'Web Performance'],
    authorId: 'marcus-lindqvist',
    publishedAt: '2026-11-09',
    readingTimeMinutes: 9,
    viewsCount: 26400,
    likesCount: 1210,
    coverIllustration: 'web',
    sections: [
      {
        id: 'state-taxonomy',
        heading: '1. Separating Server Cache, URL State, and Ephemeral UI State',
        paragraphs: [
          'Treating URL query parameters as the single source of truth for filters, pagination, and search queries makes views bookmarkable, shareable, and resilient across browser navigation.',
        ],
      },
    ],
  },
  {
    id: 'art-10',
    slug: 'formal-verification-tla-plus-distributed-protocols',
    title: 'Practical Formal Verification: Catching Consensus Bugs Before Production',
    subtitle: 'Writing compact TLA+ specifications to exhaustively model network partitions, stale leaders, and disk reordering.',
    excerpt: 'Integration tests verify the happy path; model checking explores millions of adversarial interleavings in seconds before a single line of production code ships.',
    category: 'emerging-tech',
    categoryLabel: 'Emerging Tech',
    tone: 'lavender',
    tags: ['Formal Methods', 'TLA+', 'Consensus', 'Reliability'],
    authorId: 'marcus-lindqvist',
    publishedAt: '2026-11-05',
    readingTimeMinutes: 14,
    viewsCount: 19800,
    likesCount: 940,
    coverIllustration: 'distributed',
    sections: [
      {
        id: 'invariants',
        heading: '1. Encoding Safety Invariants and Liveness Properties',
        paragraphs: [
          'By expressing monotonic commit indexes and single-leader-per-term invariants in TLA+, TLC model checking uncovers subtle split-brain edge cases in minutes.',
        ],
      },
    ],
  },
];
