# Frontend

The React application uses TypeScript, React Router and Vite. [App.tsx](src/App.tsx) defines the routes. [Pages](src/pages) contain the role-specific workflows, [components](src/components) hold shared UI and [api](src/api) handles server requests.

Start the backend using the [root instructions](../README.md#quick-start). From this directory, run:

```powershell
npm ci
npm run dev
```

Open [localhost:5173](http://localhost:5173). Keep the same hostname across login and subsequent requests.

| Command | Check |
| --- | --- |
| `npm run typecheck` | TypeScript diagnostics |
| `npm test` | Vitest suite |
| `npm run build` | TypeScript and production assets in dist |
| `npm run preview` | Local preview of the production build |

For full browser checks, install Chrome and Edge and run `.\scripts\run_e2e.ps1` from the repository root. The script starts temporary services against the test database. Check both 360 px and 1280 px layouts and report browsers separately.
