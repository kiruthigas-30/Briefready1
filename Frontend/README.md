# BriefReady Frontend (Next.js 15 + React 19)

The interactive web application for **BriefReady**, pairing a scroll-linked 39-frame cinematic entrance hero and botanical surface layers with a full-stack requirement analysis workspace backed by FastAPI + MongoDB.

## Stack

- **Next.js 15** (App Router) with **React 19** and **TypeScript** (`strict: true`)
- **Tailwind CSS 3** (`tailwind.config.ts`)
- **GSAP + ScrollTrigger** (`@gsap/react`) for scroll-linked hero frame choreography
- **Motion for React** (`motion/react`) for modal and UI transitions
- **React Hook Form + Zod** for client validation
- **ESLint 9** + `eslint-config-next@15.5.29` (`eslint.config.mjs`)

## Project Structure

```text
Frontend/
├── app/
│   ├── api/[...path]/route.ts       # Runtime Node API proxy (reads API_PROXY_TARGET dynamically)
│   ├── background/[filename]/route.ts # Serves 39 tracked _000.._038 hero JPEGs with ETag 304 caching
│   ├── blank-page-bg/route.ts       # Serves botanical background WebP with ETag 304 caching
│   ├── globals.css, icon.svg, layout.tsx, page.tsx
├── components/
│   ├── auth/                        # AuthModalProvider & Login/Register modal with focus restoration
│   ├── demo/                        # Interactive DemoWorkspace (public preview + authenticated workspace)
│   ├── layout/                      # Navbar & Footer
│   ├── sections/                    # Hero, HeroSequenceCanvas, DoorwayFallback, HowItWorks, Features, FinalCta
│   └── ui/                          # AmbientCanvas (pauses when offscreen/hidden), BriefReadyLogo
├── hooks/                           # useActiveSection, useReducedMotion
├── lib/
│   ├── animations/                  # GSAP registration & smooth scroll helpers
│   ├── api/                         # client.ts (timeout/401 refresh lock), auth.ts, workspace.ts, organizations.ts
│   ├── auth-validation.ts           # Login/Register Zod schemas & role type guards
│   ├── hero-frames.ts               # Exact manifest of 39 tracked frames (_000 through _038)
│   └── sample-data.ts               # Unauthenticated public demo dataset
├── tests/                           # Node native test runner suite (client & schema tests)
├── Background/                      # 39 hero JPEG frames
├── blank page bg/                   # Botanical WebP artwork
├── Dockerfile                       # Multi-stage non-root Node 20 container
└── eslint.config.mjs                # Next.js Core Web Vitals + TypeScript flat ESLint config
```

## Environment Variables

Copy `.env.example` to `.env.local` for local development:

```powershell
copy .env.example .env.local
```

- `NEXT_PUBLIC_API_URL` (default `http://localhost:8000/api`): Browser-visible API base. Any loopback URL automatically routes browser requests through same-origin `/api/*` so `SameSite=Lax` HttpOnly auth cookies stay first-party.
- `API_PROXY_TARGET` (local default `http://127.0.0.1:8000/api`, Docker default `http://backend:8000/api`): Server-side destination used at runtime by `app/api/[...path]/route.ts`.

Never place backend secrets or MongoDB credentials in Frontend environment variables.

## Running Locally & Testing

```powershell
cd Frontend
npm ci
npm run dev
```

Open `http://localhost:3000`.

Quality checks:

```powershell
npm test             # Node native unit/contract tests (tests/*.test.ts)
npx tsc --noEmit     # Strict TypeScript compilation check
npm run lint         # ESLint (next/core-web-vitals + next/typescript)
npm run build        # Production build check
```
