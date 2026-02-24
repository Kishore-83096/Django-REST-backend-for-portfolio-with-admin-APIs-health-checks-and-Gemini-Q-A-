# Portfolio Intelligence API (Django Backend)

A Django REST backend for a personal portfolio platform.

This project provides:
- Portfolio data APIs (profile, skills, projects, experience, education, contacts)
- Admin-only create APIs for managing portfolio content
- Health monitoring APIs for app, database, and Google Cloud Storage
- Gemini-powered question answering APIs from dataset content

## Tech Stack

- Django 6
- Django REST Framework
- PostgreSQL
- Google Cloud Storage (`django-storages`, `google-cloud-storage`)
- `python-dotenv` for environment config

## Project Structure

```text
django/
  .env
  .gitignore
  dataset.txt
  db.sqlite3
  manage.py
  README.md
  requirements.txt
  apps/
    __init__.py
    api/
      __init__.py
      admin.py
      apps.py
      models.py
      tests.py
      urls.py
      views.py
      migrations/
        __init__.py
    portfolio/
      __init__.py
      admin.py
      apps.py
      models.py
      serializers.py
      tests.py
      urls.py
      views.py
      migrations/
        __init__.py
        0001_initial.py
        0002_contact.py
        0003_remove_skill_level_remove_skill_name_skill_backend_and_more.py
  config/
    __init__.py
    asgi.py
    settings.py
    urls.py
    wsgi.py
  profiles/
    <uploaded-profile-images>
```

### Directory and File Purpose

- `.env`: runtime configuration (database, cloud storage, secrets, debug flags).
- `.gitignore`: git exclusions for secrets, caches, local DB, generated files.
- `dataset.txt`: source knowledge dataset used by Gemini/Q&A APIs.
- `db.sqlite3`: local SQLite database file (used when PostgreSQL is not configured).
- `manage.py`: Django CLI entry point (`runserver`, `migrate`, `test`, etc.).
- `README.md`: project documentation and API guide.
- `requirements.txt`: Python dependency lock list for this backend.

- `apps/`: Django app package container.
- `apps/__init__.py`: marks `apps` as a Python package.

- `apps/api/`: AI/Q&A app.
- `apps/api/__init__.py`: package marker for `api` app.
- `apps/api/admin.py`: Django admin registrations for `api` app models.
- `apps/api/apps.py`: app config (`apps.api`).
- `apps/api/models.py`: database models for `api` app (if used).
- `apps/api/tests.py`: tests for `api` app.
- `apps/api/urls.py`: URL routes for `/api/...` endpoints.
- `apps/api/views.py`: request handlers for health, suggestions, ask endpoints.
- `apps/api/migrations/__init__.py`: migration package marker.

- `apps/portfolio/`: portfolio domain app.
- `apps/portfolio/__init__.py`: package marker for `portfolio` app.
- `apps/portfolio/admin.py`: admin registrations for portfolio models.
- `apps/portfolio/apps.py`: app config (`apps.portfolio`).
- `apps/portfolio/models.py`: core data models (profile, skills, experience, projects, education, contacts).
- `apps/portfolio/serializers.py`: DRF serializers for validation/output payloads.
- `apps/portfolio/tests.py`: API and behavior tests for portfolio app.
- `apps/portfolio/urls.py`: URL routes for portfolio endpoints.
- `apps/portfolio/views.py`: health, aggregate read, and admin create API views.
- `apps/portfolio/migrations/__init__.py`: migration package marker.
- `apps/portfolio/migrations/0001_initial.py`: initial portfolio schema migration.
- `apps/portfolio/migrations/0002_contact.py`: adds `Contact` model.
- `apps/portfolio/migrations/0003_remove_skill_level_remove_skill_name_skill_backend_and_more.py`: updates `Skill` schema to category columns.

- `config/`: Django project configuration package.
- `config/__init__.py`: package marker.
- `config/asgi.py`: ASGI entry point for async deployments.
- `config/settings.py`: global Django settings (DB, apps, storage, middleware, env wiring).
- `config/urls.py`: root URL router including app URL includes.
- `config/wsgi.py`: WSGI entry point for sync deployments.

- `profiles/`: uploaded profile media directory (local/media storage path or cached local uploads).

## Ignored Files and Folders (Git)

The following are intentionally ignored via `.gitignore`:

- Virtual environments: `.venv/`, `venv/`, `env/`, `ENV/`
- Environment/secrets: `.env`, `.env.*` (except `.env.example`)
- Local databases: `db.sqlite3`, `*.sqlite3`
- Upload/media artifacts: `media/`, `profiles/`, `staticfiles/`
- Python caches: `__pycache__/`, `*.pyc`, `*.pyo`
- Test and tooling caches: `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`, `.tox/`, `.nox/`
- Coverage/build outputs: `.coverage*`, `htmlcov/`, `build/`, `dist/`, `*.egg-info/`
- IDE/OS files: `.vscode/`, `.idea/`, `.DS_Store`, `Thumbs.db`

## Setup

1. Create and activate venv
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

2. Install dependencies
```powershell
pip install -r requirements.txt
```

3. Apply migrations
```powershell
python manage.py migrate
```

4. Run server
```powershell
python manage.py runserver
```

## Docker

### Files Added

- `Dockerfile`
- `.dockerignore`
- `docker-compose.yml`

### Run With Docker Compose (Local)

Build and start:
```powershell
docker compose up --build
```

Run in detached mode:
```powershell
docker compose up --build -d
```

Stop:
```powershell
docker compose down
```

API will be available at:
- `http://127.0.0.1:8000/api/`

### Notes

- Container uses your `.env` via `env_file` in `docker-compose.yml`.
- Startup entrypoint can run migrations (`RUN_MIGRATIONS=true`) and static collection (`COLLECTSTATIC=true`).
- If you use Google Cloud Storage private credentials, mount your service account JSON and set `GOOGLE_APPLICATION_CREDENTIALS` in `.env`.

## Deploy to Google Cloud Run via GitHub

This repo now includes:
- `.github/workflows/deploy-cloud-run.yml`
- `entrypoint.sh` for consistent container startup in Cloud Run and local Docker

### 1. Prepare Google Cloud

1. Create Artifact Registry repository (Docker format) in your target region.
2. Create Cloud Run service name (or let deploy create it).
3. Create a service account with at least:
   - `roles/run.admin`
   - `roles/iam.serviceAccountUser`
   - `roles/artifactregistry.writer`
4. Configure Workload Identity Federation for GitHub Actions and allow that GitHub repo to impersonate the service account.

### 2. Configure GitHub Repo Settings

Add repository **Variables**:
- `GCP_PROJECT_ID`
- `GCP_REGION` (example: `asia-south1`)
- `GCP_ARTIFACT_REPOSITORY`
- `CLOUD_RUN_SERVICE`

Add repository **Secrets**:
- `GCP_WORKLOAD_IDENTITY_PROVIDER`
- `GCP_SERVICE_ACCOUNT` (email, e.g. `deploy-sa@project.iam.gserviceaccount.com`)

### 3. Configure Runtime Environment in Cloud Run

Set runtime env vars in Cloud Run (or extend workflow command):
- `SECRET_KEY`
- `ALLOWED_HOSTS` (include your Cloud Run URL host)
- `CSRF_TRUSTED_ORIGINS` (https URL for your frontend and/or API domain)
- Database settings (`DATABASE_URL` recommended) if not using SQLite
- `GEMINI_API_KEY`
- GCS vars if using media storage (`GS_BUCKET_NAME`, `GS_PROJECT_ID`, etc.)

### 4. Deploy

- Push to `main`, or run the workflow manually from Actions.
- Workflow builds Docker image, pushes to Artifact Registry, then deploys to Cloud Run.

### 5. Migrations

Current workflow deploys with `RUN_MIGRATIONS=False` for safer scaling behavior.
Run migrations explicitly during release (Cloud Run job, CI step, or one-off container run).

## Environment Variables

Important keys from `.env` (see `.env.example`):

- `SECRET_KEY`
- `DEBUG`
- `ALLOWED_HOSTS`
- `ENGINE`, `NAME`, `USER`, `PASSWORD`, `HOST`, `PORT` (database)
- `GS_BUCKET_NAME`, `GS_PROJECT_ID` (GCS)
- `DEFAULT_FILE_STORAGE`
- `MEDIA_URL`
- `GS_QUERYSTRING_AUTH` (optional, default false)
- `Gemini_api_key` or `GEMINI_API_KEY`

## API Base

- Base URL: `http://127.0.0.1:8000/api/`

---

## App: `apps.api`

### `GET /api/health/`
General API health endpoint.

### `GET /api/gemini-key-status/`
Checks Gemini key configuration/availability.

### `POST /api/suggestions/cache-build/`
Builds suggestions cache from dataset.

### `GET /api/suggestions/`
Returns question suggestions.

### `POST /api/ask/`
Asks a question and returns answer from dataset/Gemini flow.

---

## App: `apps.portfolio`

### Public Endpoints

### `GET /api/portfolio/health/`
Checks:
- app status
- database connectivity
- Google Cloud Storage connectivity

Response includes:
- `status`
- `app`
- `database`, `db_error`
- `cloud_storage`, `cloud_storage_error`

### `GET /api/portfolio/all-data/`
Returns complete portfolio data in one response.

Shape:
- `profiles[]`
  - base profile fields
  - nested `skills[]`
  - nested `experiences[]`
  - nested `projects[]`
  - nested `education[]`
  - nested `contacts[]`

### Admin-Only Create Endpoints (Superuser Required)

These endpoints require authenticated superuser permissions.

### `POST /api/portfolio/admin/profiles/`
Create a profile.

### `POST /api/portfolio/admin/skills/`
Create skill categories for a profile.

Skill fields:
- `frontend`
- `backend`
- `databases`
- `design_architecture_concepts`

### `POST /api/portfolio/admin/experiences/`
Create a work experience record.

### `POST /api/portfolio/admin/projects/`
Create a project record.

### `POST /api/portfolio/admin/education/`
Create an education record.

### `POST /api/portfolio/admin/contacts/`
Create contact links (`linkedin`, `github`, `email`).

## Image Upload Behavior

Image fields:
- `Profile.profile_image`
- `Project.image`

Behavior:
- Uploads go to Google Cloud Storage when GCS settings are configured.
- If a new image replaces an old one, the old image file is auto-deleted.
- On model delete, associated image file is also deleted.

## Authentication Notes

Admin create endpoints are restricted to superusers only.

Create superuser:
```powershell
python manage.py createsuperuser
```

Example POST (multipart, with image):
```bash
curl -X POST http://127.0.0.1:8000/api/portfolio/admin/profiles/ \
  -u admin:yourpassword \
  -F "full_name=Your Name" \
  -F "email=you@example.com" \
  -F "profile_image=@C:/path/to/photo.jpg"
```

## Quality Checks

Run:
```powershell
python manage.py check
python manage.py test apps.portfolio
```
