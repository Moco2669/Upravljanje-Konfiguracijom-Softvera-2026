# Upravljanje konfiguracijom softvera 2026

Simplified Docker Hub for the Software Configuration Management course.

## Branches

- `main` holds released versions only. Each release is a tagged commit.
- `develop` is the integration branch. Code here is working and tested.
- A new functionality starts from `develop` on `feature-<name>` and returns through a pull request.
- A bug reopens the original issue and is fixed on `bugfix-<name>`.

## Milestones

1. **Core** — project setup, class diagram, superadmin setup, registration, login, and profile.
2. **Repositories** — repository management, Explore, official repositories, and admin badges.
3. **Registry and operations** — Harbor, tags, Analytics, Compose, and the release workflow.

## Tests

Local tests need `UKS_TEST_DB=ON`. That selects SQLite and the local-memory cache.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
$env:UKS_TEST_DB = 'ON'
python manage.py test --noinput
```
