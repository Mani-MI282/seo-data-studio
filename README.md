<div align="center">

<img src="docs/assets/seo-data-studio.svg" alt="SEO Data Studio — SEO Intelligence Platform" width="100%">

# SEO Data Studio

**An integrated platform for SEO data analysis, crawling, and operations management**

A Persian-language, right-to-left workspace for turning SEO data into analysis, reports, and actionable tasks.

![Python](https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/Database-SQLite-003B57?logo=sqlite&logoColor=white)
![Docker](https://img.shields.io/badge/Deployment-Docker-2496ED?logo=docker&logoColor=white)
![Redis](https://img.shields.io/badge/Queue-Redis%20optional-DC382D?logo=redis&logoColor=white)
![RTL](https://img.shields.io/badge/Language-Persian%20%2F%20RTL-8B5CF6)

[Quick Start](#quick-start) · [Features](#product-features) · [Architecture](#architecture) · [Roadmap](docs/ROADMAP.md)

</div>

---

## Overview

SEO Data Studio is a local, project-based workspace for managing the SEO analysis lifecycle, from file imports and site crawling to analysis, health scoring, task management, and executive reporting. Its Streamlit interface supports Persian RTL layouts and light and dark themes.

## Technology Stack

| Technology | Role in the Project |
| --- | --- |
| Python 3.12 | Core processing and application logic |
| Streamlit | Graphical interface and dashboard |
| pandas | Tabular data processing and analysis |
| SQLite | Project and data storage |
| BeautifulSoup / lxml | HTML parsing and data extraction |
| requests | HTTP requests |
| openpyxl / xlrd | Excel reading and processing |
| python-docx | Word export |
| Redis | Optional crawl queue |
| Docker Compose | Unified environment deployment |
| pytest | Automated testing |
| Playwright | Optional browser rendering |

## Architecture

<div align="center">
<img src="docs/assets/architecture.svg" alt="SEO Data Studio architecture: UI, crawler, database, analysis and reports" width="100%">
</div>

## Product Features

### Workspace and User Interface
- Project-based dashboard with data-driven statistic cards
- Grouped navigation, header, light and dark themes, and Persian RTL interface
- Project selection, global search, and in-app notifications
- Crawl status and history access

### Data Import and Management
- Import CSV, Excel, JSON, and TXT with column mapping
- Store snapshots for periodic comparisons
- Project-based data separation
- Database backups

### Site Crawling
- Background crawling with a worker
- Local queue or optional Redis
- Configurable page limits, depth, delay, and domain scope
- Sitemap and robots.txt support
- Job status, progress, scheduling, and notifications

### SEO Analysis
- Analyze GSC, GA4, crawl, broken link, and backlink data
- Summarize internal link graphs and identify important targets and sources
- SEO health scoring with data coverage and a 'Not assessable' status
- Snapshot comparisons and URL profiles
- Rules engine and CTR simulator

### Operations and Reporting
- Tasks, notes, briefs, experiments, and knowledge base
- Excel, Word, and CSV reports
- RAG packages and local hash-based retrieval; optional embeddings with a user-provided key
- Notifications and operation scheduling

## Quick Start

### Docker (Recommended)

Start Docker Desktop. From the project directory:

```powershell
docker compose up --build -d
```

Then open [http://localhost:8502](http://localhost:8502).

```powershell
docker compose logs -f studio
docker compose down
```

Data is stored in the `studio_data` volume. A normal `down` does not delete data; avoid `down -v` without a backup.

### Optional Redis

```powershell
docker compose --profile with-redis up --build -d
```

To use the Redis queue, configure `REDIS_URL` in the runtime environment according to the project settings. Enabling the profile alone does not activate the queue.

### Run Without Docker

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m streamlit run app.py --server.port 8502
```

### Updating

```powershell
git pull
docker compose up --build -d
```

## Project Structure

```text
seo-data-studio/
├── app.py                 # Streamlit interface and routing
├── db.py                  # Database and projects
├── ingest.py              # Data ingestion
├── analyze.py             # Data analysis
├── scoring.py             # Health scoring
├── link_graph.py          # Link graph summary
├── compare_crawl.py       # Crawl comparison
├── filters_tasks.py       # Filters and tasks
├── export.py              # Report export
├── rag_export.py          # RAG package export
├── rag_retrieve.py        # Knowledge retrieval
├── rag_vector.py          # Vectors
├── notifications.py       # Notifications
├── notify_channels.py     # Notification channels
├── scheduler.py           # Scheduling
├── crawler/               # Crawling engine and worker
├── ui/                    # Theme, layout, and navigation
├── docs/                  # Documentation and SVG assets
├── tests/                 # Tests
├── Dockerfile
├── compose.yml
└── requirements.txt
```

## Testing

```powershell
docker compose run --rm studio pytest -q
```

Or in the virtual environment:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

## Data and Maintenance

- Local data directory: `data/`; main database: `data/studio.sqlite3`.
- In Docker, data is stored in the project volume.
- Back up data before upgrading.
- The default deployment is local; public deployment requires authentication and a review of deployment settings.

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md) for detailed status and development plans. Advanced features such as a rearrangeable dashboard, PDF reports, and further rules engine development are on the roadmap; the presence of a module does not mean all its capabilities are complete.

---

<div align="center">

**SEO Data Studio** · Python · Streamlit · Docker

</div>
