# NeuroScan AI

A full-stack web application for brain tumor detection from MRI scans. Made for the Web Application Development course project.

A user signs up, logs in and uploads a brain MRI. The app shows the tumor type (Glioma, Meningioma, Pituitary Tumor or No Tumor), the confidence, and a heatmap of where the AI model looked. Each scan can have a patient name and notes, which can be edited later, and all past scans are kept in the user's history.

## Group members

| Name | Part |
|---|---|
| Obil Nathaniel | Backend: Django REST API, database, authentication, AI model integration |
| Inderias Samson | Frontend: React pages, routing, styling, forms |

## Technology stack

| Layer | Technology |
|---|---|
| Frontend | React JS, CSS3, Fetch API, React Router |
| Backend | Django, Django REST Framework, JWT authentication |
| Database | SQLite |
| AI model | VGG16 transfer learning (trained by us), Grad-CAM heatmap |
| Version control | Git & GitHub |

## Features

| Requirement | How it's done |
|---|---|
| User authentication | Register and login with JWT tokens |
| CRUD operations | Create (analyze a scan), Read (history, details, stats), Update (edit patient name and notes), Delete (remove a scan) |
| API integration | React calls the Django REST API with `fetch` |
| Database connectivity | Users and scans stored in SQLite |
| Form validation | In the React forms and again on the server, with per-field messages |
| Navigation routing | React Router: login, register, dashboard, analyze, result, edit, history |
| Error handling | Clear messages for wrong login, bad files, non-MRI images, expired sessions, server down |
| Responsive design | CSS3 with media queries, works on phone and desktop |
| File uploading *(optional)* | MRI image upload |
| AI/ML features *(optional)* | Tumor classification + Grad-CAM heatmap |
| Charts & graphs *(optional)* | Dashboard chart of results by tumor type |

## Project structure

```
backend/    Django REST API + AI model   -> see backend/README.md
frontend/   React app                    -> see frontend/README.md
render.yaml optional backend hosting on Render (not used)
```

## Running it

You need two terminals: one in the `backend` folder and one in the `frontend` folder. Keep both running.

### Backend terminal (inside `backend/`)

First time only:
```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
```

Every time:
```
venv\Scripts\activate
python manage.py runserver
```
The API runs at http://127.0.0.1:8000/api/. Check it at http://127.0.0.1:8000/api/health/.

### Frontend terminal (inside `frontend/`)

First time only:
```
npm install
```

Every time:
```
npm run dev
```
Open http://localhost:5173 in the browser.

On Mac/Linux, use `python3` and `source venv/bin/activate` instead.

## Live link

**https://neuroscan-six.vercel.app**

| Part | Hosted on | Address |
|---|---|---|
| Website (React) | Vercel (free) | https://neuroscan-six.vercel.app |
| API (Django + AI model + SQLite) | PythonAnywhere (free) | https://obil2.pythonanywhere.com/api/health/ |

Create an account on the live site to try it; each user only sees their own scans. Setup steps: `frontend/README.md` (Vercel) and `backend/README.md`, section 5 (PythonAnywhere).

## Screenshots

*(To be added: login, dashboard, upload, result with heatmap, edit, history, mobile view.)*

---

⚠️ Academic project. Screening aid only, not a medical diagnosis.
