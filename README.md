# Upravljanje konfiguracijom softvera 2026

Simplified Docker Hub for the Software Configuration Management course. Work is tracked on GitHub with [GitFlow](https://www.atlassian.com/git/tutorials/comparing-workflows/gitflow-workflow).

**Course FAQ (requirements):** [Najčešće postavljana pitanja](https://docs.google.com/document/d/1egPiedKRlKCJWpcY81x0RJaT0aKg8nT_pJ-VHI2Hwwc/edit?tab=t.0)

## Class diagram

The UML class diagram lives at [`docs/uml/class-diagram.puml`](docs/uml/class-diagram.puml) (PlantUML). Render it with any PlantUML viewer or [plantuml.com](https://www.plantuml.com/plantuml).

Always keep this diagram aligned with the application's current structure and behavior. Contributors and coding agents must update it in the **same pull request** whenever they:

- Add, remove, rename, or move an application class, model, form, view, command, or middleware.
- Change a class's internal structure, including its fields, attributes, data types, default values, methods, or method parameters.
- Change inheritance, relationships between classes, multiplicities, roles, or permissions.
- Change behavior described by the diagram's notes, such as account creation, login, or the required first-login password change.

Before opening or merging a pull request, compare the diagram with the code and make sure it renders correctly.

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

To open the app without a browser certificate warning, set up a [trusted local certificate with mkcert](#trusted-local-https-with-mkcert) before starting Compose for the first time.

Open **https://127.0.0.1:8000/login/** or **https://localhost:8000/login/** after startup. Local Compose serves HTTPS only on port 8000.

On first boot, `ensure_superadmin` creates the `superadmin` account and writes the generated password to **`secrets/superadmin_password.txt`** in the repository root on your computer (path inside the container also available as `SUPERADMIN_PASSWORD_FILE`). Compose mounts the `secrets/` folder into the `web` container at `/app/secrets`, so the file remains when the container is rebuilt, recreated, or removed. This folder is ignored by Git and excluded from the Docker image. That account must change the password on first login before it can use the app. Only that superadmin can register other administrators.

Read the password on Windows:

```powershell
Get-Content secrets/superadmin_password.txt
```

On Linux/macOS:

```sh
cat secrets/superadmin_password.txt
```

After you change the password in the app, the file still contains the initial password and can be deleted.

### Reset a lost superadmin password

To set a new password without deleting the account or the database, run:

```powershell
docker compose exec web python manage.py changepassword superadmin
```

Enter the new password twice. If the app still requires the initial password change after you log in, enter your new password as the current password and choose another one.

To run tests:

```powershell
docker compose exec -e UKS_TEST_DB=ON web python manage.py test --noinput
```

## Trusted local HTTPS with mkcert

[mkcert](https://github.com/FiloSottile/mkcert) creates a local certificate authority (CA) and installs it in your computer's trusted certificates, so your browser trusts the certificate used by the app. Each developer does this on their own machine.

1. Install mkcert. On Windows:

   ```powershell
   winget install FiloSottile.mkcert
   ```

   Open a new terminal after installation. For macOS and Linux, see the [mkcert installation instructions](https://github.com/FiloSottile/mkcert#installation).

2. Create and trust the local CA. Approve the operating system's confirmation prompt:

   ```powershell
   mkcert -install
   ```

3. From the repository root, generate the app's certificate and key:

   ```powershell
   mkcert -cert-file docker/certs/localhost.crt -key-file docker/certs/localhost.key localhost 127.0.0.1 ::1
   ```

4. Start the app with `docker compose up --build -d`. If the app is already running, restart NGINX to load the new certificate:

   ```powershell
   docker compose restart nginx
   ```

5. Restart your browser and open **https://127.0.0.1:8000/login/**.

If Firefox still shows a warning, run `mkcert -CAROOT` to find the local CA folder. In Firefox, open Settings → Privacy & Security → Certificates → View Certificates → Authorities, import `rootCA.pem` from that folder, and allow it to identify websites.

The generated `localhost.crt` and `localhost.key` files are ignored by Git. Compose reuses them on later startups. If either file is missing, the `certs` service generates a new self-signed keypair from `docker/certs/openssl.cnf`, and the browser will warn about that certificate. In that case, generate a new certificate with step 3 and restart NGINX. Keep the local CA's private key (`rootCA-key.pem`) on your computer and never share it.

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
- Keep [`docs/uml/class-diagram.puml`](docs/uml/class-diagram.puml) in sync in the same pull request whenever application classes, their internal structure, their relationships, or the behavior shown in the diagram change. See [Class diagram](#class-diagram).

Do not commit `.venv/`, `.env`, `db.sqlite3`, `__pycache__/`, `secrets/`, or `.cursor/`.
