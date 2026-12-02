# Upravljanje konfiguracijom softvera 2026

Simplified Docker Hub for the Software Configuration Management course. Work is tracked on GitHub with [GitFlow](https://www.atlassian.com/git/tutorials/comparing-workflows/gitflow-workflow).

## Current status

The app is a Django project. `/admin/login/` responds. Automated tests run locally and on every pull request into `develop`.

Not built yet: registration, login for our own users, profiles, repositories, Explore, official images, badges, Analytics, and containers. Those follow the open issues on the current milestone.

## Start the app

Python 3.12 or newer. This repo is developed on 3.14.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:UKS_TEST_DB = 'ON'
$env:DJANGO_SECRET_KEY = 'choose-a-local-value'
python manage.py runserver
```

Open http://127.0.0.1:8000/admin/login/.

`UKS_TEST_DB=ON` selects SQLite and the local-memory cache, so PostgreSQL and Redis do not need to be running. Any other value selects PostgreSQL (`POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`) and Redis (`REDIS_URL`).

Set `DJANGO_SECRET_KEY` in the environment or in a gitignored `.env`. `config/settings.py` still contains a `startproject` fallback. Do not rely on that value outside this repository.

## Tests

```powershell
$env:UKS_TEST_DB = 'ON'
$env:DJANGO_SECRET_KEY = 'choose-a-local-value'
python manage.py test --noinput
```

## Layout

```
manage.py                 Django entry point
requirements.txt
config/                   project package
  settings.py             SQLite when UKS_TEST_DB=ON, otherwise PostgreSQL and Redis
  urls.py
  tests.py
.github/workflows/        pull-request test workflow
```

Domain apps are added with the issue that introduces them. There is no `Dockerfile` yet.

## Milestones

Issues for the milestone in progress live on GitHub. Later milestones stay empty until that work starts.

1. **Core** — project setup, class diagram, superadmin setup, registration, login, and profile.
2. **Repositories** — repository management, Explore, official repositories, and admin badges.
3. **Registry and operations** — Harbor, tags, Analytics, Compose, and the release workflow.

## Contributing

We use GitFlow.

- `main` holds released versions only. Each release is a tagged commit. Do not commit features here.
- `develop` is the integration branch. The code on it builds and its tests pass.
- One GitHub issue is one branch and one person. Branch from the latest `develop` as `feature-<name>`.
- Open a pull request into `develop`. The test workflow has to pass before the merge. Put `Closes #<issue>` in the pull request body.
- A bug reopens the original issue. Fix it on `bugfix-<name>`, cut from `develop`. Do not open a second issue for the same functionality.
- Take an issue from the current milestone and assign it to yourself before starting.

Do not commit `.venv/`, `.env`, `db.sqlite3`, `__pycache__/`, or `.cursor/`.
