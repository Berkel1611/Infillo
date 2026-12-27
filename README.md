# Infillo

Sklep internetowy z wydrukami 3D połączony ze społecznością. Projekt zaliczeniowy z przedmiotu *Projektowanie aplikacji internetowych* (2026/27).

## Technologie

- **Backend:** Python 3.12+, Django 5.2 LTS, Django REST Framework, PostgreSQL 17
- **Frontend:** Next.js (App Router), TypeScript, Tailwind CSS, shadcn/ui (Base UI)
- **Infrastruktura:** Docker Compose (PostgreSQL, Mailpit)

## Wymagania

- Docker Desktop
- Python 3.12+
- Node.js 20+

## Uruchomienie

### 1. Baza danych i poczta testowa

```bash
cp .env.example .env
docker compose up -d
```

Jeśli Windows zgłosi, że port 1025 jest niedostępny (zarezerwowany przez system), ustaw w `.env` inny, np. `MAILPIT_SMTP_PORT=2525`.

### 2. Backend (`api/`)

```bash
cd api
python -m venv venv
venv\Scripts\activate        # Linux / macOS: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

W `api/.env` ustaw własny `SECRET_KEY`:

```bash
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Następnie:

```bash
python manage.py migrate
python manage.py createsuperuser   # konto administratora (e-mail, nazwa użytkownika, imię, nazwisko, hasło)
python manage.py seed_dev          # opcjonalnie: konta testowe (admin, moderatorzy, użytkownik), tylko przy DEBUG=True
python manage.py runserver
```

API: http://localhost:8000, panel Django (narzędzie deweloperskie): http://localhost:8000/admin/

Wgrane zdjęcia trafiają na dysk do `api/uploads/` (inny katalog: zmienna `MEDIA_ROOT` w `api/.env`), a w bazie jest tylko ścieżka. Kopia zapasowa musi obejmować bazę i ten katalog razem. Django udostępnia te pliki tylko przy `DEBUG=True`; na produkcji robi to serwer WWW albo magazyn obiektowy.

### 3. Frontend (`web/`)

```bash
cd web
npm install
cp .env.example .env.local
npm run dev
```

Aplikacja: http://localhost:3000

## Adresy

| Usługa | Adres |
|---|---|
| Aplikacja | http://localhost:3000 |
| API | http://localhost:8000 |
| Panel Django (narzędzie deweloperskie) | http://localhost:8000/admin/ |
| Podgląd wysłanych e-maili (Mailpit) | http://localhost:8025 |
| PostgreSQL | localhost:5432 |

## Testy i jakość kodu

```bash
# backend (w api/, z aktywnym venv; pytest-django tworzy i usuwa bazę test_infillo)
pytest
ruff check .
ruff format --check .

# frontend (w web/)
npm run lint
npm run format:check
npm run build
```

## Kolorystyka

Tonację całej aplikacji określają trzy kolory bazowe. Są zapisane w bazie jako motywy: administrator zarządza nimi w `/admin/themes`, a zalogowany użytkownik wybiera własny motyw w profilu (`/account`). Goście widzą motyw domyślny.

Frontend podaje kolory jako arkusz `/theme.css`, generowany przy każdym żądaniu (`web/src/app/theme.css/route.ts`), a pozostałe kolory są z nich wyliczane w `web/src/app/globals.css`. Gdy API nie odpowiada, używane są kolory zapasowe z `web/src/shared/theme/default-theme.ts`.