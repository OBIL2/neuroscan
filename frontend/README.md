# NeuroScan AI – Frontend (React)

Inderias's part. Put the React (Vite) app in this folder.

## Uploading from the browser (no Git needed)

1. Open this `frontend` folder on GitHub: https://github.com/OBIL2/neuroscan/tree/main/frontend
2. Click **Add file → Upload files**.
3. On your computer, open your React project folder, select everything **except `node_modules`** (and `dist` if you have it), and drag it onto the page.
   - The files you need are: `src/`, `public/`, `index.html`, `package.json`, `package-lock.json`, `vite.config.js`, `eslint.config.js` (if there).
   - **Never upload `node_modules`.** It's huge, and anyone can rebuild it with `npm install`.
4. Write a short message, such as `Add upload page`, and click **Commit changes**.
5. To update a file later, upload it again. It replaces the old one. Or open the file on GitHub and click the ✏️ pencil to edit it.

GitHub's browser upload takes up to 100 files at a time, and each file must be under 25 MB. If you have more than 100 files, upload `src/` in a second go.

## Running it locally

```bash
cd frontend
npm install
npm run dev
```
It runs at http://localhost:5173. The backend must be running too (see `../backend/README.md`).

## Talking to the backend

All the API links, example responses and React code are in **`../backend/README.md`, section 3**.

API base URL: `http://localhost:8000/api`

## Pages to build

- [ ] Login and sign up
- [ ] Upload scan: file picker, preview, Analyze button, loading state
- [ ] Result: original scan and heatmap side by side, tumor type, confidence bars, description, warnings for `low_confidence` and `invalid_image`
- [ ] History: list of past scans (date, thumbnail, type, confidence); click one to reopen it; delete button
- [ ] Log out
- [ ] Disclaimer on the result page: "Screening aid only. Not a medical diagnosis."
