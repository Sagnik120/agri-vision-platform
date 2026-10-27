# Agri-Vision web app

Next.js 16 + React 19 + Tailwind front end for the Agri-Vision API (`../src/api`).

```bash
pnpm install
pnpm dev          # http://localhost:3000 (expects the API on :8000 of the same host)
pnpm lint && pnpm build
```

- `NEXT_PUBLIC_API_URL` overrides the API location (used by `../demo.sh` for tunnels).
- Farmer routes: `/dashboard` (Kisan Mitra voice assistant + classic view), `/diagnose`, `/alerts`, `/history`, `/settings`.
- Admin routes: `/admin`, `/admin/checks`, `/admin/farmers`, `/admin/alerts`, `/admin/system`.
- All UI text lives in `src/core/i18n/en.ts` and `hi.ts`. The two are type-checked for parity, so a missing Hindi key fails the build.
- The voice assistant needs internet plus Chrome/Edge for speech input, and the mic needs localhost or HTTPS. See `../docs/voice_assistant.md`.
