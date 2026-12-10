# DashAI frontend

React app for DashAI, built with [Vite](https://vite.dev/). It needs Node LTS and Yarn 3.5.0, which `packageManager` in `package.json` pins.

## Scripts

Run them from `DashAI/front`:

| Command          | What it does                                                          |
| ---------------- | --------------------------------------------------------------------- |
| `yarn install`   | Install the dependencies                                              |
| `yarn start`     | Vite dev server on http://localhost:3000                              |
| `yarn build`     | Production build into `build/`, which the backend serves at `/app/`   |
| `yarn preview`   | Serve the production build locally                                    |
| `yarn lint`      | ESLint with `eslint.config.js`                                        |
| `yarn typecheck` | `tsc --noEmit` over the `.ts` and `.tsx` files in `src/`              |

There is no frontend test suite; CI runs `yarn lint`, `yarn typecheck` and `yarn build`.

## Backend URL

The dev server calls the backend at `http://localhost:8000/api` (`VITE_API_URL` in `.env.development`), so start the backend first (`uv run python -m DashAI --no-browser` from the repository root). The production build uses `/api` (`.env.production`).
