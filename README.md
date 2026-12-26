# Chandana Sai Residency

Django application for managing rooms, bookings, guests, and payments. The local Docker setup runs the Django development server and PostgreSQL.

## Prerequisites

- Docker Desktop (including Docker Compose)
- Git, if you are cloning the repository

## Start the application

In PowerShell, from the repository folder:

```powershell
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` and set `DB_PASSWORD`, `DJANGO_SECRET_KEY`, and `DJANGO_SUPERUSER_PASSWORD` to local values. The default administrator username is `admin`; you can optionally change it with `DJANGO_SUPERUSER_USERNAME` or provide an email address with `DJANGO_SUPERUSER_EMAIL`. Start the app and database:

```powershell
docker compose up --build
```

Compose builds the web image, waits for PostgreSQL to become ready, applies database migrations, creates the configured Django superuser if it does not already exist, and starts Django. Open <http://localhost:8000>.

The Compose configuration supplies the database host as `db` and enables Django debug mode for local development. The application uses the database credentials and secret from `.env` when provided.

## Vercel deployment

When deployed on Vercel, `VERCEL_URL` and `VERCEL_PROJECT_PRODUCTION_URL` are added to Django's allowed hosts automatically. For a custom domain, add it to `DJANGO_ALLOWED_HOSTS` in the Vercel project environment variables as a comma-separated hostname (without `https://`).

Vercel cannot connect to the PostgreSQL container or a database running on your computer. Add Neon’s pooled `DATABASE_URL` to the Vercel project environment variables for both Preview and Production deployments. Django uses it in preference to the individual `DB_*` settings and requires SSL for URL-based connections. The local `.env` file is not deployed to Vercel. Redeploy and run Django migrations against the Neon database.

Vercel collects Django static files during the build when `STATIC_ROOT` is configured and serves them from its CDN. After changing static-file settings, redeploy so the CDN receives the latest CSS and JavaScript.

The Neon CLI writes `DATABASE_URL` to `.env`; Django uses it automatically for local runs too. For direct database configuration without a URL, set `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, and `DB_PORT`. `DB_HOST` must be a database hostname, not `127.0.0.1`, `localhost`, or the Docker service name `db`, when connecting from outside Docker.

## Common commands

Run these from the repository folder:

```powershell
# Start in the foreground; press Ctrl+C to stop
docker compose up

# Start in the background
docker compose up -d

# Rebuild the web image and start
docker compose up --build

# Follow application logs
docker compose logs -f web

# Run Django management commands
docker compose exec web python manage.py check

# Stop containers; database data is retained
docker compose down
```

The admin interface is available at <http://localhost:8000/admin/>. The configured superuser is created only once; changing its `.env` password later does not change the existing account's password.

## Database data

PostgreSQL data is stored in the `postgres_data` Docker volume and survives `docker compose down`. To permanently remove the database and all stored data:

```powershell
docker compose down --volumes
```

## Run without Docker

The project requires Python and PostgreSQL. Install dependencies, configure the database and Django environment variables from `.env.example`, then run:

```powershell
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

The Docker Compose configuration is intended for local development, not production deployment. Do not expose Django's development server or use development credentials in production.
