---
trigger: always_on
---

# Project Engineering & UI Standards

Follow these rules strictly across all frontend and backend changes:

1. **View File Size Limit (`<= 150` lines):**
   - Every React page, screen, or UI component file (`*.tsx`) must stay concise and must not exceed **150 lines**.
   - If a view grows beyond ~120 lines, split reusable sections into focused child components under `components/`.

2. **Strict Separation of Logic & View (MVVM / Custom Hooks):**
   - JSX view files must remain pure presentation: render markup and bind props/handlers only.
   - Never put `useState`, `useEffect`, API calls (`fetch`, `fetchApi`, `apiFetch`), or non-trivial business logic inside view files; extract them into a co-located custom hook inside that feature/screen's `hooks/` folder (e.g. `hooks/usePlayground.ts`).

3. **Folder Structure Discipline:**
   - **Frontend (`client-admin`):** `app/<route>/page.tsx` stays a thin route wrapper rendering a screen from `features/<feature>/screens/<ScreenName>/`. Shared UI lives under `shared/components/`, API helpers under `features/<feature>/api/`.
   - **Backend (`backend/app`):** Extend active slices in `app/features/<feature>/{models,repository,schemas,service,routes}.py`, external providers in `app/integrations/`, and graph logic in `app/agent/`. Keep SQL in repositories, business rules in services, and HTTP wiring in routes.

4. **Security & Code Hygiene (Production / Recruiter Grade):**
   - Never hardcode secrets, tokens, or credentials; read secrets only via configuration/env.
   - Scope every database query, local storage cache, and client query cache by `tenant_id` cleanly.
   - Never bypass auth, origin checks, or RLS guards; validate inputs server-side and handle expired tokens safely via refresh or clean re-auth.
   - Write clean, direct code without decorative comment banners, emojis, or redundant explanatory comments; document only non-obvious *why* invariants concisely.
