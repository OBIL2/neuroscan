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

**Database:** locally the backend uses **SQLite** (`db.sqlite3`), as the course requires. The live site on PythonAnywhere uses SQLite too. (Only the optional Render setup uses Postgres, because Render's free plan wipes its disk on restart.)

---

## 5. Live link for free (PythonAnywhere, no card needed)

The backend runs on PythonAnywhere's free plan at `https://<username>.pythonanywhere.com`, using SQLite. The frontend is on Vercel (see `frontend/README.md`).

**A. Create the account**
1. Sign up at **pythonanywhere.com** with a free **Beginner** account. Your username becomes your address, e.g. `obil2` gives `https://obil2.pythonanywhere.com`.
2. Confirm your email.

**B. Get the code and install (Bash console)**

Open **Consoles → Bash** and run:
```
git clone --depth 1 https://github.com/OBIL2/neuroscan.git
rm -rf neuroscan/.git neuroscan/backend/detection/ml/neuro_model.h5
cd neuroscan/backend
pip3.12 install --user --no-cache-dir -r requirements-pythonanywhere.txt
python3.12 manage.py migrate
python3.12 manage.py collectstatic --noinput
python3.12 manage.py createsuperuser
```
The second line deletes files the server doesn't need, to stay under the free 512 MB. If `pip3.12` isn't found, use `pip3.13` and `python3.13` everywhere, and pick 3.13 in step C.

**C. Create the web app (Web tab)**
1. **Add a new web app → Next → Manual configuration** (not "Django") **→ Python 3.12 → Next**.
2. Under **Code**, set both **Source code** and **Working directory** to `/home/<username>/neuroscan/backend`.
3. Click the **WSGI configuration file** link. Delete everything in it, paste in the contents of `backend/pythonanywhere_wsgi.py`, change the 3 lines marked `CHANGE ME` (`FRONTEND_URL` is the Vercel address), and click **Save**.
4. Under **Static files**, add URL `/static/` with directory `/home/<username>/neuroscan/backend/staticfiles`.
5. Under **Security**, turn **Force HTTPS** on.
6. Click the green **Reload** button at the top.
7. Open `https://<username>.pythonanywhere.com/api/health/`. It should show `{"status": "ok"}`.

**D. Keep it running**

Free web apps switch off after a month. Once a month, open the **Web** tab and click **Run until 1 month from today**.

**E. Update after code changes on GitHub**

In a Bash console:
```
cd ~ && git clone --depth 1 https://github.com/OBIL2/neuroscan.git neuroscan_new
rm -rf neuroscan_new/.git neuroscan_new/backend/detection/ml/neuro_model.h5
cp neuroscan/backend/db.sqlite3 neuroscan_new/backend/ && rm -rf neuroscan && mv neuroscan_new neuroscan
cd neuroscan/backend && python3.12 manage.py migrate && python3.12 manage.py collectstatic --noinput
```
Then click **Reload** on the Web tab. Your users and scans are kept, because the database file is copied across.

**Other option:** `render.yaml` deploys to Render instead, but Render may ask for a card to verify the account.

Tested with all 8 demo images: every one was classified correctly.

**Note on the heatmap:** Grad-CAM shows where the model was looking, kept inside the head. It's an approximate region, not an exact tumor outline. Mention this in the report.

⚠️ Academic project. Screening aid only, not a medical diagnosis.
