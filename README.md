# Maker Inventory

A full-stack electronics component inventory, physical storage mapper, bill-of-materials (BOM) build tracker, and resistor color-band scanner. Built with **FastAPI**, **PostgreSQL**, **SQLAlchemy**, **React 19**, **Vite**, and **Tailwind CSS v4**.

## Screenshots

| Component Inventory | Physical Storage Map |
| --- | --- |
| ![Component Inventory](screenshots/inventory.png) | ![Physical Storage Map](screenshots/storage.png) |
| *Live stock counts, search/category filters, low-stock alerts, and supplier links.* | *Interactive cabinet, drawer, and compartment explorer.* |

| Projects & BOM Tracker | Resistor Color-Band Scanner |
| --- | --- |
| ![Projects & BOM Tracker](screenshots/projects.png) | ![Resistor Color-Band Scanner](screenshots/scanner.png) |
| *Build readiness, shortage alerts, and atomic stock deduction.* | *Drag-and-drop photo upload, EIA band decoding, and quick inventory add.* |

## Features & Architecture

* **Component Inventory (`backend/routers/components.py`):**
  * Full CRUD management with live `+/-` stock adjustment controls.
  * Real-time search, category filtering, and a one-click **Low stock** toggle based on each part's `min_threshold`.
  * Dynamic vendor sourcing links (**DigiKey**, **Mouser**, **Farnell**, **Direnc.net**) generated automatically by `backend/services.py` using URL-encoded part names (preserving symbols like `Ω`).
  * One-click **Export CSV** for the currently filtered inventory view.

* **Physical Storage Map (`backend/routers/locations.py`):**
  * Hierarchical organization by **Cabinet → Drawer → Compartment**.
  * Clicking any drawer queries PostgreSQL (`GET /api/v1/components/?location_id=...`) to display its exact contents.
  * Occupied drawers are protected from accidental deletion until parts are moved or removed.

* **Projects & Bill of Materials (`backend/routers/projects.py`):**
  * Tracks build readiness, stock coverage percentage, total build cost per unit, and exact missing quantities.
  * Missing parts display inline **vendor links** right inside the project card so you can reorder immediately.
  * **Build 1 unit** executes an atomic PostgreSQL transaction (`SELECT ... FOR UPDATE` in ascending component ID order) that deducts every required BOM component at once.
  * **Protected Deletions:** Attempting to delete a component currently referenced in a project BOM returns a `409 Conflict` error naming the blocking project(s).

* **Resistor Scanner (`backend/routers/recognition.py`):**
  * Upload or drag-and-drop resistor images (`JPG`, `PNG`, `WEBP`, up to 10 MB).
  * Displays the decoded EIA color bands and resistance value with an editable **human-in-the-loop** verification form before saving to inventory.
<!--  * *Note:* The `cv_engine/` directory is reserved for the OpenCV computer vision engine; the endpoint currently supports filename-based fallback decoding (e.g., `220_ohm.jpg`, `1k_ohm.jpg`, `10k_ohm.jpg`). -->

## Project Structure

```text
maker-inventory/
├── backend/                # Python FastAPI REST API + PostgreSQL ORM
│   ├── routers/            # Route handlers (components, locations, projects, recognition)
│   ├── database.py         # SQLAlchemy engine & session management
│   ├── main.py             # FastAPI entrypoint & /health endpoint
│   ├── models.py           # Database models (StorageLocation, Component, Project, ProjectItem)
│   ├── schemas.py          # Pydantic request/response schemas
│   ├── services.py         # Supplier link generation & helper logic
│   ├── seed.py             # Sample workshop database seeder (40 parts, 2 projects)
│   ├── requirements.txt    # Python dependencies (backend only)
│   ├── .env.example        # Environment variable template (local dev)
│   ├── Dockerfile          # Python 3.12 + FastAPI container image
│   └── .dockerignore
├── cv_engine/              # Reserved directory for the OpenCV vision engine
├── docs/
│   └── screenshots/        # Application screenshots
├── frontend/               # React 19 + TypeScript + Vite web application
│   ├── public/             # Static assets (favicon.png)
│   ├── src/
│   │   ├── api.ts          # Typed API client mapped to backend schemas
│   │   ├── App.tsx         # Complete UI (Inventory, Storage, Projects, Scanner)
│   │   ├── index.css       # Design system, layout styles & EIA band colors
│   │   └── main.tsx        # React entrypoint
│   ├── package.json        # Node/JavaScript dependencies (frontend only)
│   ├── pnpm-lock.yaml      # Lockfile for pnpm
│   ├── tsconfig.json       # TypeScript configuration
│   ├── vite.config.ts      # Vite dev server & /api proxy to port 8000
│   ├── nginx.conf          # Production Nginx config & API reverse proxy
│   ├── Dockerfile          # Multi-stage Node 22 + Nginx container image
│   └── .dockerignore
├── .env.example            # Root environment variable template (Docker Compose)
├── .gitattributes          # Cross-platform LF line-ending normalization
├── docker-compose.yml      # PostgreSQL + FastAPI + Nginx stack definition
└── README.md
```

## Prerequisites

* **Local development:**
  * **Python 3.10+** (for `backend/`)
  * **Node.js 20+** and **pnpm** (or **npm**) (for `frontend/`)
  * **PostgreSQL 15+** (required for `UNIQUE NULLS NOT DISTINCT` on storage locations)
* **Docker deployment:**
  * **Docker** and **Docker Compose** (replaces local Python, Node.js, and PostgreSQL installs)
* **Git** *(optional — only needed if cloning the repository instead of downloading the ZIP archive)*

## First-Time Setup (Local Development)

### 1. Get the Repository

Choose **either** option below to get the source code and enter the project root folder.

**Option A — Clone with Git:**

```bash
git clone https://github.com/adnanobest/maker-inventory.git
cd maker-inventory
```

**Option B — Download and extract the ZIP with `curl` (no Git required):**

*Windows (PowerShell):*

```powershell
curl.exe -L https://github.com/adnanobest/maker-inventory/archive/refs/heads/main.zip -o maker-inventory.zip
Expand-Archive -Path maker-inventory.zip -DestinationPath .
cd maker-inventory-main
```

*(Note: Using `curl.exe` instead of `curl` avoids the built-in `Invoke-WebRequest` alias on Windows PowerShell 5.1.)*

*macOS / Linux:*

```bash
curl -L https://github.com/adnanobest/maker-inventory/archive/refs/heads/main.zip -o maker-inventory.zip
unzip maker-inventory.zip
cd maker-inventory-main
```

> **Important:** Make sure your terminal is inside the **project root** (`maker-inventory/`, or `maker-inventory-main/` if you downloaded the ZIP) before running the `cd backend` or `cd frontend` commands below.

### 2. Initialize PostgreSQL

1. Make sure the PostgreSQL service is running:
   * **Windows:** Open **Services** (`services.msc`) and confirm the `postgresql-x64-*` service is **Running** (or start it there).
   * **macOS (Homebrew):** `brew services start postgresql@16`
   * **Linux:** `sudo systemctl start postgresql`

2. Connect to PostgreSQL as the admin user (`postgres`):
   * **Windows:** Open **SQL Shell (psql)** from the Start Menu (or pgAdmin), or run `psql -U postgres` if `psql` is on your `PATH`.
   * **macOS / Linux:** `psql -U postgres` (or `sudo -u postgres psql`).

3. Create a dedicated user and database (replace the placeholder password with your own):

```sql
CREATE USER maker_user WITH PASSWORD 'your_strong_password';
CREATE DATABASE maker_inventory OWNER maker_user;
\q
```

*(If you prefer to use the existing `postgres` superuser locally, you can skip `CREATE USER` and just run `CREATE DATABASE maker_inventory;`.)*

> **Table creation:** You do **not** need to create tables manually. Both `seed.py` and the FastAPI startup lifespan automatically create all tables and constraints (`Base.metadata.create_all`).

### 3. Backend Setup & `.env` Configuration

From the **project root**, navigate into `backend/`, create a virtual environment, and install Python dependencies:

*Windows (PowerShell):*

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

*macOS / Linux:*

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Copy the environment template to create `backend/.env`:

*Windows (PowerShell):*

```powershell
Copy-Item .env.example .env
```

*macOS / Linux:*

```bash
cp .env.example .env
```

Open `backend/.env` and fill in your PostgreSQL settings to match Step 2:

```dotenv
POSTGRES_USER=maker_user
POSTGRES_PASSWORD=your_strong_password
POSTGRES_DB=maker_inventory
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Optional full connection string override (leave empty for normal local/Docker use).
DATABASE_URL=
```

| Variable | Required | Default | Notes |
| --- | --- | --- | --- |
| `POSTGRES_USER` | Yes\* | — | Database role created in Step 2 (or `postgres`). |
| `POSTGRES_PASSWORD` | Yes\* | — | Password for that role. Special characters (`@`, `:`, `/`, `#`, `?`) are safe here. |
| `POSTGRES_DB` | Yes\* | — | Name of the PostgreSQL database (`maker_inventory`). |
| `POSTGRES_HOST` | No | `localhost` | Use `localhost` for local Postgres (Docker Compose sets this to `db` automatically). |
| `POSTGRES_PORT` | No | `5432` | Change only if PostgreSQL listens on a non-default port. |
| `DATABASE_URL` | No | *(empty)* | Optional full URL override (e.g., managed cloud Postgres). `postgres://` and `postgresql://` are automatically rewritten to `postgresql+psycopg://`. |

*\*Required whenever `DATABASE_URL` is empty. Leaving `DATABASE_URL` empty is recommended for local and Docker setups because `backend/database.py` builds the URL safely with SQLAlchemy's `URL.create()`.*

*(Tip: `database.py` reads `backend/.env` first, then a root `.env`, and OS/Docker environment variables always take precedence over both.)*

Seed the database with the sample workshop dataset (12 storage locations, 40 components including 3 low-stock items, and 2 demo projects — `5V USB-C Regulator` ready to build and `ESP32 Weather Station` short 1× BME280), then start the API server:

```bash
python seed.py
uvicorn main:app --reload
```

* Running `python seed.py` on a non-empty database safely skips seeding.
* To wipe all existing tables and re-seed from scratch, run `python seed.py --reset`.

Server endpoints:

* **API base URL:** `http://127.0.0.1:8000`
* **Interactive Swagger docs:** `http://127.0.0.1:8000/docs`
* **Health check:** `http://127.0.0.1:8000/health`

*(Keep this terminal running.)*

### 4. Frontend Setup (React + Vite)

Open a **second terminal** at the **project root**:

```bash
cd frontend
pnpm install
pnpm dev
```

*(If you prefer `npm` instead of `pnpm`, delete `frontend/pnpm-lock.yaml` first, then run `npm install` and `npm run dev`.)*

Open **`http://localhost:5173`** in your browser. Vite automatically proxies `/api` and `/health` requests to `http://127.0.0.1:8000`, so no extra CORS configuration is needed in development.

## Running the App Again (After First-Time Setup)

Once you have finished the setup above, you do **not** need to recreate the virtual environment, reinstall packages, re-create `.env`, or re-seed PostgreSQL.

1. Confirm the PostgreSQL service is running (if it isn't configured to start automatically on boot).

2. **Terminal 1 (Backend)** — from the **project root**:

   *Windows (PowerShell):*

   ```powershell
   cd backend
   .\.venv\Scripts\Activate.ps1
   uvicorn main:app --reload
   ```

   *macOS / Linux:*

   ```bash
   cd backend
   source .venv/bin/activate
   uvicorn main:app --reload
   ```

3. **Terminal 2 (Frontend)** — from the **project root**:

   ```bash
   cd frontend
   pnpm dev
   ```

4. Open **`http://localhost:5173`**. When you're done, press **`Ctrl+C`** in each terminal to stop the servers.

## Production Build Check (Optional)

You only need this step to verify that TypeScript and Vite compile cleanly into `frontend/dist/` (it is not required for day-to-day development). Because `pnpm build` writes static files and exits without starting a server:

1. In a terminal inside `frontend/` (either a new terminal after `cd frontend`, or your frontend terminal after stopping `pnpm dev` with **`Ctrl+C`**), run:

   ```bash
   pnpm build
   ```

2. To continue using the app afterward:
   * **Keep developing (hot reload):** run `pnpm dev` again.
   * **Test the compiled production bundle locally:** run `pnpm preview` (serves `frontend/dist/` at `http://localhost:5173` and reuses Vite's `/api` and `/health` proxy while the backend is running). Press **`Ctrl+C`** when finished.

## Docker Deployment

To run PostgreSQL (`db`), the FastAPI backend (`backend`), and the compiled React frontend behind Nginx (`frontend`) using Docker Compose:

1. From the **project root**, copy the **root** `.env.example` to `.env` (Docker Compose reads `.env` from the repository root, not `backend/.env`):

   *Windows (PowerShell):*

   ```powershell
   Copy-Item .env.example .env
   ```

   *macOS / Linux:*

   ```bash
   cp .env.example .env
   ```

   Open `.env` and fill in `POSTGRES_USER`, `POSTGRES_PASSWORD`, and `POSTGRES_DB` (if your password contains `$`, escape it as `$$`). `docker-compose.yml` automatically sets `POSTGRES_HOST=db` and `POSTGRES_PORT=5432` for the backend container.

2. Build and start the stack:

   ```bash
   docker compose up --build -d
   ```

3. Seed the database once after the containers report healthy:

   ```bash
   docker compose exec backend python seed.py
   ```

4. Open **`http://localhost:8080`** in your browser (or point `cloudflared` / your reverse proxy at `http://127.0.0.1:8080`). Check `http://localhost:8080/health` to confirm the Nginx → FastAPI proxy is working.

Useful day-to-day commands (run from the **project root**):

```bash
docker compose up -d       # Start again after first build (no rebuild or re-seed needed)
docker compose ps          # Check running container status & health
docker compose logs -f     # Stream live logs
docker compose down        # Stop containers (preserves database volume)
```

*(Avoid `docker compose down -v` unless you intentionally want to wipe the PostgreSQL data volume.)*

## Key API Endpoints

| Method | Endpoint | Description |
| --- | --- | --- |
| `GET` | `/health` | Check API availability |
| `GET` / `POST` | `/api/v1/components/` | List/filter or create components |
| `PATCH` / `DELETE` | `/api/v1/components/{id}` | Update or delete a component (`409` if referenced in a BOM) |
| `PATCH` | `/api/v1/components/{id}/adjust-stock` | Increment or decrement component quantity |
| `GET` / `POST` | `/api/v1/locations/` | List or create storage locations |
| `DELETE` | `/api/v1/locations/{id}` | Delete an empty storage location |
| `GET` / `POST` | `/api/v1/projects/` | List or create BOM projects |
| `POST` | `/api/v1/projects/{id}/build` | Atomically deduct BOM stock for 1 unit |
| `DELETE` | `/api/v1/projects/{id}` | Delete a project |
| `POST` | `/api/v1/recognition/scan-resistor` | Decode resistor image color bands |