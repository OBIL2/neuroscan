# NeuroScan AI – Backend (Django)

Obil's part. It runs `neuro_model.h5` (VGG16, 4 classes) and gives the React app an API for:
login, analyzing a brain MRI (with a Grad-CAM heatmap), and scan history.

---

## 1. Run it (first time)

You need **Python 3.10–3.13**. TensorFlow is **not** needed: the model runs with the lightweight `ai-edge-litert` runtime.

**Already set up from before?** Run `pip install -r requirements.txt` and `python manage.py migrate` again. The requirements changed.

**Windows**
```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser      # optional: for the /admin page
python manage.py runserver
```

**Mac / Linux**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

The API is now at **http://localhost:8000/api/**. Leave this terminal open.

**Every time after that:** activate the venv, then run `python manage.py runserver`.

The first prediction takes a moment while the model loads. After that, each one takes well under a second.

---

## 2. Quick test (optional)

```bash
# make an account
curl -X POST http://localhost:8000/api/register/ -H "Content-Type: application/json" -d "{\"username\":\"obil\",\"password\":\"test1234\"}"

# log in -> copy the "access" value
curl -X POST http://localhost:8000/api/token/ -H "Content-Type: application/json" -d "{\"username\":\"obil\",\"password\":\"test1234\"}"

# analyze a demo image (paste your token)
curl -X POST http://localhost:8000/api/predict/ -H "Authorization: Bearer PASTE_TOKEN" -F "image=@demo_images/Glioma 1.jpg"
```

---

## 3. API reference (for Inderias)

Base URL: `http://localhost:8000/api`

Everything except **register** and **token** needs this header:
`Authorization: Bearer <access token>`

| What | Method + URL | Send | Get back |
|---|---|---|---|
| Sign up | `POST /register/` | JSON `{username, password}` | `201 {username}` or `400` |
| Log in | `POST /token/` | JSON `{username, password}` | `{access, refresh}` or `401` |
| Refresh login | `POST /token/refresh/` | JSON `{refresh}` | `{access}` |
| Who am I | `GET /me/` | – | `{username}` |
| **Create:** analyze scan | `POST /predict/` | form-data: `image` (required), `patient_name`, `notes` (optional) | `201` a **Scan** (below) |
| **Read:** history | `GET /scans/` | – | list of **Scan**, newest first |
| **Read:** one scan | `GET /scans/<id>/` | – | a **Scan** |
| **Update:** edit scan | `PATCH /scans/<id>/` | JSON `{patient_name?, notes?}` | the updated **Scan** |
| **Delete:** remove scan | `DELETE /scans/<id>/` | – | `204` |
| Stats (for charts) | `GET /stats/` | – | see below |
| Server check | `GET /health/` | – | `{status: "ok"}` |

### Validation rules (check these in the forms too)
| Field | Rule |
|---|---|
| `username` | Required, 3–30 characters, letters, numbers or `_`, not already taken (case-insensitive) |
| `password` | Required, 6–128 characters |
| `image` | Required; JPG, PNG, BMP or WEBP; under 10 MB |
| `patient_name` | Optional; at most 100 characters; letters, spaces, `.` `-` `'` only |
| `notes` | Optional; at most 1000 characters |

### Errors
Every `400` error has the same shape. `error` is a summary, and `fields` has one message per wrong field, so each message can go under its input:
```json
{
  "error": "Username must be 3-30 characters: letters, numbers or underscores.",
  "fields": {
    "username": "Username must be 3-30 characters: letters, numbers or underscores.",
    "password": "Password must be at least 6 characters."
  }
}
```
- `401`: not logged in or the token expired. Send the user to the login page.
- `404`: the scan doesn't exist, or it belongs to another user.
- If the server can't be reached, `fetch` throws an error. Show something like "Server not reachable."

The access token lasts 8 hours. Any `401` means you need to log in again.

### A Scan looks like this
```json
{
  "id": 1,
  "created_at": "2026-12-03T01:08:46+00:00",
  "patient_name": "Ali Khan",
  "notes": "First visit",
  "status": "ok",
  "prediction": "Glioma",
  "confidence": 0.992,
  "description": "A tumor originating from glial cells. Requires immediate specialist review.",
  "probabilities": {
    "Glioma": 0.992,
    "Meningioma": 0.001,
    "No Tumor": 0.0001,
    "Pituitary Tumor": 0.006
  },
  "original": "http://localhost:8000/api/images/1/88b6c74c-.../original.jpg",
  "heatmap": "http://localhost:8000/api/images/1/88b6c74c-.../heatmap.jpg"
}
```
- `original` and `heatmap` are image URLs. Put them straight into `<img src=...>`. They don't need the login header.
- `status`:
  - `ok`: show the result normally.
  - `low_confidence`: the confidence is under 60%. Show the result with a warning such as "Low confidence, try a clearer scan."
- For `No Tumor`, `heatmap` is just the plain scan, with no overlay.

### Stats
```json
{
  "total": 3,
  "by_type": { "Glioma": 2, "Meningioma": 0, "No Tumor": 0, "Pituitary Tumor": 1 },
  "low_confidence": 0,
  "average_confidence": 0.8877,
  "last_scan_at": "2026-12-03T15:09:52+00:00"
}
```
Use `by_type` for a bar or pie chart on the dashboard.

### Not an MRI
If the upload isn't a brain MRI, `/predict/` returns this, and nothing is saved:
```json
{ "status": "invalid_image", "error": "This does not look like a brain MRI. Please upload a grayscale MRI scan." }
```
Other upload problems return a `400` error (see **Errors** above).

### React example
```js
const API = import.meta.env.VITE_API_URL || "http://localhost:8000/api";

// log in
const r = await fetch(`${API}/token/`, {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({ username, password }),
});
const { access } = await r.json();
localStorage.setItem("token", access);

// analyze
const fd = new FormData();
fd.append("image", file);
const res = await fetch(`${API}/predict/`, {
  method: "POST",
  headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
  body: fd,
});
const scan = await res.json();

// history
const list = await (await fetch(`${API}/scans/`, {
  headers: { Authorization: `Bearer ${localStorage.getItem("token")}` },
})).json();

// update (edit patient name / notes)
const upd = await fetch(`${API}/scans/${id}/`, {
  method: "PATCH",
  headers: {
    "Content-Type": "application/json",
    Authorization: `Bearer ${localStorage.getItem("token")}`,
  },
  body: JSON.stringify({ patient_name: "Ali Khan", notes: "Follow-up in 3 months" }),
});
if (!upd.ok) {
  const err = await upd.json();   // err.fields.patient_name, err.fields.notes
}
```

CORS already allows `http://localhost:5173` (Vite's default). If React runs on another port, add it to `CORS_ALLOWED_ORIGINS` in `config/settings.py`.

---

## 4. What's inside

```
backend/
  config/settings.py                 settings (read from environment variables in production)
  config/urls.py                     /admin and /api routes
  detection/ml/vgg16_features.tflite VGG16 feature extractor (lightweight model file)
  detection/ml/head.npz              classifier head weights
  detection/ml/neuro_model.h5        original trained Keras model (source of the two files above)
  detection/ml/predictor.py          preprocessing, MRI check, prediction, Grad-CAM heatmap
  detection/models.py                Scan table (user, patient name, notes, result, images)
  detection/views.py                 the API endpoints
  detection/management/commands/     ensure_admin (creates the admin account on the server)
  tools/export_lite.py               rebuilds the lightweight files from neuro_model.h5 (needs TensorFlow)
  demo_images/                       8 test scans (2 per class)
```

The lightweight model gives the same predictions and heatmaps as the original `.h5` model; this was checked on all 8 demo images. It uses about 300 MB of RAM instead of over 1 GB, so it fits on free hosting.

---

**Database:** locally the backend uses **SQLite** (`db.sqlite3`), as the course requires. Online, Render uses Postgres, because its free plan wipes the disk on restart and would erase an SQLite file. The code is the same; only the `DATABASE_URL` setting changes.

---

## 5. Deploying for free (Render)

The repo has a `render.yaml` file at the top level. It sets up the API and a free Postgres database.

1. Sign up at **render.com** with your GitHub account.
2. Click **New → Blueprint** and pick the **neuroscan** repo.
3. Render asks for three values:
   - `ADMIN_USERNAME` and `ADMIN_PASSWORD`: your login for `/admin`
   - `CORS_ALLOWED_ORIGINS`: the frontend's address, such as `https://neuroscan.vercel.app`. Leave it empty until the frontend is deployed, then fill it in under **Environment**.
4. Click **Apply**. The first build takes a few minutes.
5. When it's done, open `https://<your-service>.onrender.com/api/health/`. It should show `{"status": "ok"}`.

The API address for the frontend is then `https://<your-service>.onrender.com/api`.

**Free-tier notes:**
- The server sleeps after 15 minutes without visitors. The next request takes about a minute to wake it up, so open the site a minute before you demo it.
- Render may ask for a card to verify the account. If it does and you can't add one, demo from your laptop instead.
- Free Render databases can expire after a while. Check the database page in Render for its date, and recreate it before grading if needed.

Tested with all 8 demo images: every one was classified correctly.

**Note on the heatmap:** Grad-CAM shows where the model was looking, kept inside the head. It's an approximate region, not an exact tumor outline. Mention this in the report.

⚠️ Academic project. Screening aid only, not a medical diagnosis.
