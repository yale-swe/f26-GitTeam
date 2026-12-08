# Frontend

Next.js application. The root [README](../README.md) covers setup, environment variables, and deployment. This file is the map of `frontend/` and the exact way to add a test.

Run commands from this directory:

```bash
npm install
npm run dev          # http://localhost:3000
npm test
npm run test:watch
npm run lint
npx tsc --noEmit
npm run build
```

Copy `.env.example` to `.env.local` before `npm run dev`. Tests do not need those values, Postgres, or a running backend. `tests/setup.ts` sets placeholder Supabase variables.

## Layout

| Path | Role |
| --- | --- |
| `src/app/` | Routes. Each `page.tsx` renders one component from `src/components/`. |
| `src/components/<Name>/` | The screen or shared control, and its CSS module. |
| `src/components/DiscordChannelPicker/` | Shared Discord channel list and bot invite. Onboarding and the health page both use it. |
| `src/lib/api.ts` | Calls the FastAPI backend with the signed-in user's token. |
| `src/lib/github.ts` | GitHub install URL, repository choice, and sync. |
| `src/lib/projectDraft.ts` | The plan held in the browser until the project is created. |
| `src/lib/supabase/` | Google sign-in clients. |
| `tests/` | Vitest and Testing Library. Config: `vitest.config.ts`. `@/` means `src/`. |

| Route | Component |
| --- | --- |
| `/` | `Landing` |
| `/login` | `GoogleSignInButton` |
| `/projects` | `ProjectsLoader` |
| `/projects/new` | `CreateProject` |
| `/projects/new/import` | `SpecImport` |
| `/projects/new/integrations` | `ConnectIntegrations` |
| `/projects/new/review` | `ProjectReview` |
| `/health` | `HealthDashboardLoader` |
| `/milestones` | `MilestonesLoader` |
| `/milestones/[milestoneId]` | `MilestoneLoader` |
| `/integrations/github/callback` | `GitHubCallback` |

## Add a test

Vitest runs `tests/*.test.ts` and `tests/*.test.tsx` in jsdom. It loads `tests/setup.ts`, which adds the Testing Library matchers.

1. Create `tests/<feature>.test.tsx`. Use `tests/<feature>.test.ts` for a function that does not render.
2. Import the code under test from `@/components/...` or `@/lib/...`.
3. Render with `render` from `@testing-library/react`. Find elements with `screen.getByRole` or `await screen.findByRole`. Change them with `fireEvent` or `@testing-library/user-event`.
4. Do not call the backend. Mock the module the component imports. Copy the shape used in `tests/integrations.test.tsx`:

   ```ts
   vi.mock("@/lib/api", async (importOriginal) => ({
     ...(await importOriginal<typeof import("@/lib/api")>()),
     listProjects: vi.fn(),
   }));
   ```

   Replace `listProjects` with the functions that screen calls. In `beforeEach`, call `mockReset()` and set what each mock returns. In `afterEach`, call `cleanup()`.
5. Run the file:

   ```bash
   npm test -- tests/<feature>.test.tsx
   ```

6. Lint it:

   ```bash
   npx eslint tests/<feature>.test.tsx
   ```

A `test.todo("shows the empty state")` is a placeholder. Delete that line. Add `test("shows the empty state", () => { ... })`, render the component in that state, and assert the text or role the user should see.

CI uses Node.js 22 and runs `npm test`, `npm run lint`, `npx tsc --noEmit`, and `npm run build`.
