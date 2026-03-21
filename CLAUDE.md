# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## What This Is

A self-hosted web app at `recs.marks.dk` that extracts place recommendations from Instagram posts and commits them to an Obsidian vault as structured markdown files via GitHub PRs.

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, uvicorn |
| URL extraction | Instaloader (Instagram captions) + Ollama (local LLM, `llama3.2:3b`) |
| Image extraction | Anthropic Claude API (`claude-sonnet-4-20250514`), Pillow for compression |
| GitHub integration | PyGithub |
| Frontend | React 19 + Vite + Tailwind CSS v4 |
| Deployment | Docker Compose + Caddy reverse proxy on Hetzner VPS |

## Running Tests

```bash
uvx --with pyyaml --with pydantic pytest tests/ -v
```

No local Python venv is used for tests — they run via `uvx` with inline deps. A `.venv/` exists on the server for the running app but is gitignored.

## Deploying

The app runs as a Docker container (`vault-recs`) on port 8100, reverse-proxied by Caddy at `recs.marks.dk`.

```bash
# 1. Build the frontend (output goes to frontend/dist/, mounted into the container)
cd /opt/multisite/apps/recs/frontend && npm run build

# 2. Rebuild and restart the container
cd /opt/multisite/apps/recs && sudo docker compose down && sudo docker compose up -d --build

# 3. Verify
curl -s http://127.0.0.1:8100/api/health
```

The Docker Compose setup:
- Builds the backend from `backend/Dockerfile` (Python 3.12-slim, uvicorn on port 8100)
- Mounts `frontend/dist/` into `/app/static` for the SPA
- Reads secrets from `.env` (never committed)
- Joins the shared `web` Docker network for Caddy routing
- Binds to `127.0.0.1:8100` (loopback only — Caddy handles public traffic)

For `.env` changes, always use `docker compose down && docker compose up -d` (not `restart`), since restart doesn't reload env vars.

## Architecture

Two extraction paths, same output:

1. **URL flow**: Instagram URL → Instaloader fetches caption → Ollama extracts structured places (with location and type)
2. **Screenshot flow**: Uploaded images → Claude vision extracts structured places (with location and type)

Both produce an `ExtractionResult` (list of `Place` objects), previewed in the UI (where the user can edit, choose category, review duplicates), then committed to the vault via GitHub API.

```
Browser (recs.marks.dk)
  │
  ▼
FastAPI backend (Docker, port 8100)
  ├── POST /api/extract/url        → Instaloader + Ollama
  ├── POST /api/extract/images     → Claude vision
  ├── POST /api/check-duplicates   → Vault duplicate detection
  ├── POST /api/commit             → GitHub PR
  └── GET  /api/health
```

The backend also serves the frontend SPA — `main.py` mounts `/assets` from the static dir and falls back to `index.html` for all other paths.

## Key Files

| File | Purpose |
|---|---|
| `backend/main.py` | FastAPI app, route handlers, SPA serving |
| `backend/models.py` | Pydantic models: `Place`, `Source`, `ExtractionResult`, `CommitRequest`, `DuplicateInfo` |
| `backend/markdown_gen.py` | Generates Obsidian markdown; `TYPE_TO_CATEGORY` mapping, `category_for_place()` |
| `backend/github_commit.py` | Creates branch, commits files, opens PR via PyGithub; uses `vault_check` for dedup |
| `backend/vault_check.py` | Duplicate detection: `normalize_name()`, `classify_match()`, `check_duplicates()` |
| `backend/extractors/image_extractor.py` | Claude vision extraction (screenshots), image compression via Pillow |
| `backend/extractors/url_extractor.py` | Instaloader + Ollama extraction (URLs), `parse_ollama_response()` |
| `backend/config.py` | Settings from environment variables |
| `frontend/src/App.jsx` | React SPA entry point |
| `frontend/src/components/PreviewPanel.jsx` | Editable preview with duplicate badges, category selector, commit action |
| `docker-compose.yml` | Container definition |
| `backend/Dockerfile` | Python 3.12-slim image, uvicorn server |

## Data Model

### Place

```python
class Place(BaseModel):
    name: str                    # "Early June"
    handle: str = ""             # "earlyjuneparis" (Instagram, without @)
    description: str = ""        # "Wine bar near Canal St Martin"
    neighborhood: str = ""       # "10th arrondissement"
    type: str = "restaurant"     # AI-inferred type (see below)
```

The `handle` field auto-strips leading `@` via a Pydantic validator.

### ExtractionResult

```python
class ExtractionResult(BaseModel):
    source: Source               # type ("url"/"screenshots"), url, account, title
    location: str = ""           # City/region extracted by AI
    tags: list[str] = []         # Auto-generated from location + type
    places: list[Place] = []
    category: str = "Restaurants"  # User-selectable overview category
```

### Duplicate Detection

Before committing, the frontend calls `/api/check-duplicates` which checks place names against existing vault files using accent-insensitive, case-insensitive matching. It also detects comma-separated partial matches (e.g., "Brand" matches "Brand, Austria"). Each place gets a status: `new`, `in_vault`, or `similar`.

### Place Types → Vault Categories

The AI extractors infer a `type` for each place. For individual place files, `category_for_place()` maps the type to a vault category:

| Place type | Vault category |
|---|---|
| restaurant, bar, wine bar | Restaurants |
| cafe | Cafes |
| bakery | Bakeries |
| hotel | Hotels |
| attraction, museum, park, beach | Attractions |
| city, town | Cities |
| lake | Lakes |
| hiking | Hiking |
| shop | Shops |

Unknown types default to `Restaurants`.

Overview/collection notes use a user-selected category (default: `Restaurants`). The frontend provides a dropdown with additional categories: Brands, Wines, Watches, Bikes.

### Per-Place Tags

Each place file gets tags combining: location tags + place type (e.g., `paris`, `restaurant`). Tags are deduplicated.

### Vault Output Format

**Individual place** (`References/{name}.md`):
```yaml
---
title: "Early June"
url:
  - https://www.instagram.com/earlyjuneparis/
categories:
  - Restaurants
tags:
  - paris
  - restaurant
created: "2026-03-21"
modified: "2026-03-21"
---
```

**Overview** (`References/{title}.md`):
```yaml
---
title: "Dua Lipa Paris Recommendations"
categories:
  - Restaurants
tags:
  - paris
  - restaurants
created: "2026-03-21"
modified: "2026-03-21"
url:
  - https://www.instagram.com/service95/
---

# Dua Lipa Paris Recommendations

1. [[Early June]] — Wine bar near Canal St Martin
2. [[Le Servan]] — Neo-bistro in the 11th
```

## Vault Conventions to Follow

The target vault has strict conventions. Key rules for this app:

- `categories` must be from the taxonomy (Restaurants, Cafes, Hotels, Attractions, Cities, etc.)
- `url` uses list format: `url:\n  - https://...`
- Geographic values go in `country`/`city` fields or tags, never in categories
- Tags are lowercase (`paris`, `restaurant`, not `Paris`, `Restaurant`)
- Files go in `References/`

## Environment Variables

Stored in `.env` (gitignored, never committed):

```
ANTHROPIC_API_KEY=...      # For Claude vision extraction
GITHUB_TOKEN=...           # Fine-grained PAT scoped to vault repo
GITHUB_REPO=...            # owner/repo for the Obsidian vault
VAULT_PLACES_PATH=References
OLLAMA_URL=http://...      # Ollama endpoint for URL extraction
OLLAMA_MODEL=llama3.2:3b
```

## Ollama Prompt Design

The URL extractor asks Ollama to return a structured JSON object with `location` and `places` fields. Each place includes a `type` field constrained to the known place types. The `parse_ollama_response()` function handles markdown fences, preamble text, and normalizes both array and object responses.

The image extractor uses the same structure but via Claude vision API, with automatic image compression (Pillow) to stay under Claude's 5MB limit.
