# NeuroScan AI – Frontend (React)

Inderias Samson's part. Build the React app in this folder.

## Course rules for the frontend

| Rule | What it means here |
|---|---|
| **React JS** | Create the app with Vite: `npm create vite@latest frontend -- --template react` (JavaScript) |
| **CSS3** | Write your own CSS files (no Tailwind or Bootstrap). Use flexbox/grid and variables |
| **Responsive design** | Must work on a phone. Use `@media` queries, e.g. `@media (max-width: 768px)` |
| **Fetch API** | Use `fetch` for all API calls (not axios) |
| **React Router** | `npm install react-router-dom`; every page has its own URL |
| **Form validation** | Check every form before sending, and show the backend's `fields` errors under each input |
| **Error handling** | Show a clear message for every failure: wrong login, bad file, server down, expired login |
| **No copying** | Write the code yourselves; don't copy a project from GitHub |

## Pages and routes

| Route | Page | What it does |
|---|---|---|
| `/login` | Login | Username + password, link to sign up |
| `/register` | Sign up | Username, password, confirm password |
| `/` | Dashboard | Welcome, total scans, a **chart** of results by tumor type (`GET /stats/`), button to analyze |
| `/analyze` | Upload | Pick image, preview, optional patient name + notes, Analyze button, loading spinner |
| `/scans/:id` | Result | Scan and heatmap side by side, tumor type, confidence bars, description, warnings, **Edit** and **Delete** buttons |
| `/scans/:id/edit` | Edit | Form to change patient name and notes (`PATCH /scans/<id>/`) |
| `/history` | History | List or table of past scans (date, thumbnail, patient, type, confidence); click to open |
| `*` | Not found | Simple 404 page with a link home |

Only `/login` and `/register` are open to everyone. All other pages redirect to `/login` if there's no token.

A navbar on every logged-in page: Dashboard · Analyze · History · Logout.

Disclaimer on the result page: "Screening aid only. Not a medical diagnosis."

## CRUD (what the teacher checks)

| | Page | API |
|---|---|---|
| **Create** | Upload | `POST /predict/` |
| **Read** | History, Result, Dashboard | `GET /scans/`, `GET /scans/<id>/`, `GET /stats/` |
| **Update** | Edit | `PATCH /scans/<id>/` |
| **Delete** | Result (with an "Are you sure?" step) | `DELETE /scans/<id>/` |

## Validation to do in the forms

- **Sign up:** username 3–30 characters (letters, numbers, `_`); password at least 6; confirm password must match
- **Login:** both fields required
- **Upload:** an image is required; JPG/PNG/BMP/WEBP only; under 10 MB; patient name letters only (max 100); notes max 1000
- **Edit:** same rules for patient name and notes

The backend checks the same rules and returns `{"error": "...", "fields": {...}}`. Show those messages too.

## Talking to the backend

All API links, example responses and React code are in **`../backend/README.md`, section 3**.

Write the API address like this, so the same code works locally and online:
```js
const API = import.meta.env.VITE_API_URL || "http://localhost:8000/api";
```

## Running it locally

```bash
cd frontend
npm install
npm run dev
```
It runs at http://localhost:5173. The backend must be running too (see `../backend/README.md`).

## Uploading from the browser (no Git needed)

1. Open this folder on GitHub: https://github.com/OBIL2/neuroscan/tree/main/frontend
2. Click **Add file → Upload files**.
3. Drag in everything from your React project **except `node_modules`** (and `dist`): `src/`, `public/`, `index.html`, `package.json`, `package-lock.json`, `vite.config.js`, `vercel.json`.
4. Write a short message, such as `Add upload page`, and click **Commit changes**.

The browser takes up to 100 files at a time, each under 25 MB. To change one file, open it on GitHub and click the ✏️ pencil.

## Live link for free (Vercel)

Live at **https://neuroscan-six.vercel.app**. The `vercel.json` file in this folder makes page refreshes work with React Router.

To set it up again:
1. Sign up at **vercel.com** (Hobby plan) with GitHub, then click **Add New → Project** and import **neuroscan**.
2. Set **Root Directory** to `frontend`. The framework (Vite) is detected automatically.
3. Add the environment variable `VITE_API_URL` = `https://obil2.pythonanywhere.com/api`.
4. Click **Deploy**.
5. If the site's address changes, put the new address in the backend's WSGI file on PythonAnywhere (`FRONTEND_URL`) and click **Reload** there. Otherwise the browser blocks the API calls (CORS).

Every push to GitHub redeploys the site automatically.
