# Tech Blog — Light Editorial Technology Publication

A production-ready React + TypeScript + Vite web application implementing the **Tech Blog** light-mode technical editorial design system.

## Tech Stack

- **React 18 + TypeScript 5** (Strict mode enabled)
- **Vite 6** with route-level lazy loading and manual vendor chunk splitting
- **Tailwind CSS 3** with warm ivory editorial palette (`#FAF8F5` canvas, `#FFFFFF` cards, `#E6E1D8` stone hairlines, `#2563EB` cobalt primary, and pastel discipline accents)
- **React Router v6** covering all main publication, personalization, authentication, dashboard, and error screens
- **TanStack Query v5** for server-state caching and refetching
- **Zustand v5** (persisted) for bookmarks, likes, followed topics/authors, reading progress history, and local demo sessions
- **React Hook Form + Zod** for client-side schema validation
- **Axios** with clean service abstraction (`VITE_DATA_MODE=mock` vs `VITE_DATA_MODE=api`)
- **Lucide React**, **ESLint 9**, and **Prettier**

## Getting Started

```bash
cp .env.example .env
npm install
npm run dev
```

## Available Scripts

- `npm run dev` — Start Vite development server (`http://localhost:5173`)
- `npm run build` — Typecheck and generate production bundle in `dist/`
- `npm run preview` — Preview the production build locally
- `npm run typecheck` — Run `tsc --noEmit`
- `npm run lint` — Run ESLint across `.ts` and `.tsx` files
- `npm run format` — Format files with Prettier

## Project Structure

```text
src/
├── components/
│   ├── articles/      # ArticleCard, light-mode syntax CodeBlock
│   ├── newsletter/    # Validated NewsletterBanner
│   └── ui/            # Button, Badge, Input, CoverIllustration, Skeletons/Empty/ErrorBoundary
├── constants/         # Pastel tones, 10 engineering disciplines, onboarding topics
├── hooks/             # TanStack Query hooks & SEO document title hook
├── layouts/           # MainLayout (sticky nav, search, mobile drawer, footer) & AuthLayout
├── pages/             # All route-level screens + auth/ sub-routes
├── routes/            # Lazy-loaded AppRouter configuration
├── schemas/           # Zod validation schemas
├── services/          # Axios client, articleService, authService, and mock/ dataset
├── store/             # Zustand persisted reader state
├── types/             # TypeScript interfaces
└── utils/             # Classname and formatting helpers
```

## Connecting a Live Backend API

By default, `.env.example` sets `VITE_DATA_MODE=mock` so every page, filter, bookmark, recommendation engine, and form works immediately in the browser without external servers. To connect a live REST API:

1. Set `VITE_DATA_MODE=api` and `VITE_API_BASE_URL=https://api.yourdomain.com/v1` in `.env`.
2. Implement the endpoints referenced in `src/services/articleService.ts` and `src/services/authService.ts`.
