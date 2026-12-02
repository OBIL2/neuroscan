# NeuroScan AI – Backend (Django)

Obil's part. It runs `neuro_model.h5` (VGG16, 4 classes) and gives the React app an API for:
login, analyzing a brain MRI (with a Grad-CAM heatmap), and scan history.

---

## 1. Run it (first time)

You need **Python 3.10–3.12** (TensorFlow 2.20 doesn't support every newer version yet).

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

The first prediction takes a few seconds while the model loads. After that, each one takes about 1 second.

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
| Sign up | `POST /register/` | JSON `{username, password}` (password ≥ 6 chars) | `201 {username}` or `400 {error}` |
| Log in | `POST /token/` | JSON `{username, password}` | `{access, refresh}` or `401` |
| Refresh login | `POST /token/refresh/` | JSON `{refresh}` | `{access}` |
| Who am I | `GET /me/` | – | `{username}` |
| Analyze scan | `POST /predict/` | form-data, field `image` (JPG/PNG/BMP/WEBP, < 10 MB) | a **Scan** (below) |
| History | `GET /scans/` | – | list of **Scan**, newest first |
| One scan | `GET /scans/<id>/` | – | a **Scan** |
| Delete scan | `DELETE /scans/<id>/` | – | `204` |

The access token lasts 8 hours. Any `401` means you need to log in again.

### A Scan looks like this
```json
{
  "id": 1,
  "created_at": "2026-12-03T01:08:46+00:00",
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
  "original": "http://localhost:8000/media/scans/original/scan.png",
  "heatmap": "http://localhost:8000/media/scans/heatmap/heatmap.png"
}
```
- `original` and `heatmap` are image URLs. Put them straight into `<img src=...>`.
- `status`:
  - `ok`: show the result normally.
  - `low_confidence`: the confidence is under 60%. Show the result with a warning such as "Low confidence, try a clearer scan."
- For `No Tumor`, `heatmap` is just the plain scan, with no overlay.

### Not an MRI
If the upload isn't a brain MRI, `/predict/` returns this, and nothing is saved:
```json
{ "status": "invalid_image", "error": "This does not look like a brain MRI. Please upload a grayscale MRI scan." }
```
Other upload problems return `400 {"error": "..."}`.

### React example
```js
const API = "http://localhost:8000/api";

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
```

CORS already allows `http://localhost:5173` (Vite's default). If React runs on another port, add it to `CORS_ALLOWED_ORIGINS` in `config/settings.py`.

---

## 4. What's inside

```
backend/
  config/settings.py          settings (CORS, JWT, media)
  config/urls.py              /admin and /api routes
  detection/ml/neuro_model.h5 our trained model
  detection/ml/predictor.py   preprocessing, MRI check, prediction, Grad-CAM heatmap
  detection/models.py         Scan table (user, images, result)
  detection/views.py          the API endpoints
  detection/urls.py           API URLs
  demo_images/                8 test scans (2 per class)
```

Tested with all 8 demo images: every one was classified correctly.

**Note on the heatmap:** Grad-CAM shows where the model was looking, kept inside the head. It's an approximate region, not an exact tumor outline. Mention this in the report.

⚠️ Academic project. Screening aid only, not a medical diagnosis.
