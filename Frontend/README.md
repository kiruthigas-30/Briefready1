# BriefReady: Public Frontend

The public-facing frontend for **BriefReady**, an AI-powered project scope and requirement intelligence platform.

This build is frontend only. It uses predefined sample data. It does not connect to MongoDB, Gemini, or any authentication backend.

## Stack

- Next.js 15 (App Router) with React 19 and TypeScript
- Tailwind CSS 3 (brand tokens in `tailwind.config.ts`)
- GSAP and ScrollTrigger (via `@gsap/react`) for scroll-driven motion
- Motion for React (`motion/react`) for modal, menu and state transitions
- React Hook Form and Zod for form validation
- Lucide React for icons
- Space Grotesk (headings) and Inter (body) via `next/font`

## Getting started

```bash
npm install
npm run dev
```

Open http://localhost:3000.

Other scripts: `npm run build`, `npm start`, `npm run lint`.

## Hero media

The hero uses `public/media/doorway-to-garden.mp4` if present. Place your supplied cinematic video there. If the file is missing or fails to load, the hero shows a built-in CSS doorway-to-garden scene. No video was supplied with this build, so the fallback is the one currently shown.

The video is an ordinary MP4, not a frame sequence, so it is not scrubbed by seeking. Scroll drives the camera approach (scale), the golden mist and the copy fade, all through ScrollTrigger. This keeps the effect smooth and reversible without relying on video seek performance.

## Project structure

```
app/
  layout.tsx              Root layout: fonts, metadata, auth provider, navbar
  page.tsx                The single long-scrolling page
  globals.css             Base styles, keyframes, reduced-motion rules
components/
  auth/                   Login and register modal, provider and context hook
  layout/                 Navbar (sticky, active indicator, mobile menu), footer
  sections/               Hero, hero fallback, How It Works, Features, Final CTA
  demo/                   Interactive demo workspace (state, panels, brief preview)
  ui/                     Logo, ambient canvas (petals and motes)
hooks/                    useReducedMotion, useActiveSection
lib/
  animations/gsap.ts      Single GSAP and ScrollTrigger registration point
  sample-data.ts          Demo request, requirements, questions, brief content
  nav.ts                  Navigation items and section ids
  motion.ts, utils.ts     Small helpers
```

## Experience map

| Experience | Where it lives |
| --- | --- |
| Landing and cinematic hero | `#home` (`components/sections/hero.tsx`) |
| How It Works | `#how-it-works` |
| Features | `#features` |
| Login | Modal, opened from navbar, mobile menu, or footer |
| Register | Modal, opened from navbar, mobile menu, final CTA, or footer |
| Live Demo | `#demo` (`components/demo/`) |

## Demo behaviour

- Classification counts (4 confirmed, 2 unclear, 2 missing) are derived from the sample dataset.
- Filter tabs update the visible list. Selecting an item highlights its source phrase in the request and shows its explanation and evidence.
- Clarification answers move the linked item to "Pending review". Confirming the revision marks it confirmed, and the counts and brief update.
- Everything is held in memory per page load.

## Auth behaviour

Login and register validate input and show loading states. They never authenticate or create accounts. After submit, they show a notice saying the feature is a frontend preview. The Google button is a clearly labelled placeholder.

## Accessibility and motion

- Reduced motion is respected in CSS and in JavaScript. GSAP timelines and the ambient canvas are skipped.
- Modals trap focus, close with Escape, and restore focus to the trigger.
- Semantic landmarks, labelled form fields, `aria-invalid` and `aria-describedby` on errors, and visible focus rings.

## Known placeholders

- Footer links to Terms of Service and Privacy Policy point to `#terms` and `#privacy`. Add those pages or update the links when the legal copy exists.
- Recharts was listed in the brief as "where required". No chart is needed in the current demo, so it is not installed.

## Recommended next steps

1. Add the supplied hero video and optionally a poster image for faster first paint.
2. Replace the CSS doorway fallback with an optimised WebP still of the two reference images.
3. Move `sample-data.ts` behind an API layer when the backend is ready.
4. Wire the auth forms to the real authentication flow with server-side validation.
5. Add Playwright tests for modal focus behaviour, demo state transitions, and reduced-motion output.
6. Add an OG image and structured metadata for search and sharing.
