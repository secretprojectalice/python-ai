# Frontend

React 19, react-router **v8** (v7-style API: `createBrowserRouter`), TanStack Query, `openapi-fetch`, Tailwind v4 with hand-written shadcn-style components in `src/components/ui`. The theme tokens are CSS variables in `src/index.css` (`.dark` class). Use `corepack pnpm` (not installed globally). TypeScript is pinned to 6.x because typescript-eslint doesn't support TS 7 yet.

## API and data
- Types come from the backend: `corepack pnpm gen:api` after any backend schema change. No hand-written types or mocks for the API.
- After a mutation whose response is the new state (e.g. `PATCH /profile`), write it into the query cache with `setQueryData` before navigating. Invalidation alone leaves stale data for one render, which caused the "onboarding twice" bug. Fake APIs in tests should answer with a small delay, or they hide this class of bug.
- Components that copy query data into local state at mount (Quiz, the exercise Workspace) see whatever is cached at that moment. Either keep the cache current (`setQueryData` on mutation success, as in `useAnswerQuiz`; `removeQueries` after bulk changes, as in `useResetProgress`) or wait for this visit's fetch (`isFetchedAfterMount`, as in `ExercisePage`).
- `saveFiles` calls are serialised, and `useFiles` waits for them, so a quick leave-and-return never reads files older than the last save.
- `EventSource` must be closed on the `done` event; otherwise it reconnects and the server replays the whole run. On `open`, the run state resets, because the server replays from the start.

## Editor (Monaco)
- Monaco must stay uncontrolled: `defaultValue` plus `onChange`. Passing `value` back on each keystroke makes the cursor jump to the end. Models are per path, so paths carry a per-visit prefix, and that visit's models are disposed on leave.
- The exercise page keeps the editor state in `Workspace`, keyed by the files query's `dataUpdatedAt`, so Reset remounts it from fresh files (no setState in effects).
- Monaco 0.57 creates its own web workers; don't set `MonacoEnvironment.getWorker`. Its package `exports` map `monaco-editor/<x>` to `esm/vs/<x>.js`. It's bundled locally (`src/editor/monaco.ts` plus `loader.config`) and lazy-loaded with the `/exercises/:id` route.

## React
- Effects must use braces when calling a function: `useEffect(() => { el.scrollIntoView() })`. Chrome's scroll methods return a Promise; returned from an effect, React later calls it as the cleanup ("destroy is not a function").
- Every route has `errorElement: <RouteError />` (`src/components/RouteError.tsx`).
- The developer tools card on the profile page renders only in `pnpm dev` (`import.meta.env.DEV`).
- Per-browser choices live in `localStorage` under `academy.*` keys: the theme (`ThemeToggle`), the course outline (two keys: `academy.outlineOpen` for lessons and other pages, `academy.outlineOpenExercise` for exercise pages, hidden by default) and the instructions width via `useStoredState` (`src/lib/useStoredState.ts`), which falls back to the default when storage is unavailable.

## Dev server
- The Vite proxy targets `127.0.0.1:8000`, not `localhost`: Node may resolve `localhost` to `::1` while uvicorn binds IPv4 only.
- The proxy target can be overridden with `API_TARGET=http://127.0.0.1:<port>`, e.g. for isolated smoke tests next to running dev servers.
