# NeuroScan AI

Brain tumor MRI classification web app: Django backend + React frontend.

Upload a brain MRI and get the tumor type (Glioma, Meningioma, Pituitary Tumor or No Tumor), a confidence score and a Grad-CAM heatmap of where the model looked. Users log in and can see their scan history.

| Part | Folder | Owner |
|---|---|---|
| Backend API + model (VGG16, `neuro_model.h5`) | `backend/` | Obil Nathaniel |
| Frontend (React + Vite) | `frontend/` | Inderias Samson |

- **Run the backend / API reference:** see [`backend/README.md`](backend/README.md)
- **Frontend:** see [`frontend/README.md`](frontend/README.md)

**Deployment (free):** backend on Render (`render.yaml`), frontend on Vercel. Steps are in each folder's README.

⚠️ Academic project. Screening aid only, not a medical diagnosis.
