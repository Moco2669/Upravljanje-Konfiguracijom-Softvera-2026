# Upravljanje konfiguracijom softvera 2026

Simplified Docker Hub for the Software Configuration Management course. Work is tracked on GitHub with [GitFlow](https://www.atlassian.com/git/tutorials/comparing-workflows/gitflow-workflow).

## Run with Docker

Start Docker Desktop in Linux containers mode. From the repository root, on first setup:

```powershell
Copy-Item .env.example .env
```

On Linux/macOS: `cp .env.example .env`.

Replace both placeholder values in `.env`, then start the app:

```powershell
docker compose up --build -d
```

On first `docker compose up`, the `certs` service creates a local self-signed keypair under `docker/certs/` (gitignored) from `docker/certs/openssl.cnf`. Open **https://127.0.0.1:8000/login/** after startup. Firefox will warn about that certificate — choose Advanced → Accept the Risk and Continue. Local Compose speaks HTTPS only on that port (Firefox HTTPS-Only Mode resets plain `http://` URLs).

On first boot, `ensure_superadmin` creates the `superadmin` account and writes the generated password to **`secrets/superadmin_password.txt`** inside the `web` container (path also available as `SUPERADMIN_PASSWORD_FILE`). That account must change the password on first login before it can use the app. Only that superadmin can register other administrators.

```powershell
docker compose exec web cat secrets/superadmin_password.txt
```

To run tests:

```powershell
docker compose exec -e UKS_TEST_DB=ON web python manage.py test --noinput
```

## Start without Docker

Use Python 3.14 to match Docker and CI.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:UKS_TEST_DB = 'ON'
$env:DJANGO_SECRET_KEY = 'choose-a-local-value'
python manage.py migrate
python manage.py ensure_superadmin
python manage.py runserver
```

Open http://127.0.0.1:8000/login/. The generated superadmin password is in `secrets/superadmin_password.txt` (gitignored).

## Tests

```powershell
$env:UKS_TEST_DB = 'ON'
$env:DJANGO_SECRET_KEY = 'choose-a-local-value'
python manage.py test --noinput
```

## Milestones

Issues for the milestone in progress live on GitHub. Later milestones stay empty until that work starts.

1. **Core** — project setup, basic Docker Compose setup, class diagram, superadmin setup, registration, login, and profile.
2. **Repositories** — repository management, Explore, official repositories, and admin badges.
3. **Registry and operations** — Harbor, tags, Analytics, additional Compose services, and the release workflow.

## Contributing

We use GitFlow.

- `main` holds released versions only. Each release is a tagged commit. Do not commit features here.
- `develop` is the integration branch. The code on it builds and its tests pass.
- One GitHub issue is one branch and one person. Branch from the latest `develop` as `feature-<name>`.
- Open a pull request into `develop`. The test workflow has to pass before the merge. Put `Closes #<issue>` in the pull request body.
- A bug reopens the original issue. Fix it on `bugfix-<name>`, cut from `develop`. Do not open a second issue for the same functionality.
- Take an issue from the current milestone and assign it to yourself before starting.

Do not commit `.venv/`, `.env`, `db.sqlite3`, `__pycache__/`, or `.cursor/`.
