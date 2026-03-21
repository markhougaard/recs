# CLAUDE.md

This file provides guidance to Claude Code when working with this repository.

## What This Is

A self-hosted web app at `recs.marks.dk` that extracts place recommendations from Instagram posts and commits them to an Obsidian vault (`github.com/markhougaard/marks-obsidian-vault`) as structured markdown files via GitHub PRs.

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.12, FastAPI, Pydantic v2, uvicorn |
| URL extraction | Instaloader (Instagram captions) + Ollama (local LLM, `llama3.2:3b`) |
| Image extraction | Anthropic Claude API (Sonnet), Pillow for compression |
| GitHub integration | PyGithub |
| Frontend | React + Vite + Tailwind CSS |
| Deployment | Docker + Caddy reverse proxy on Hetzner VPS |

## Running Tests

```bash
uvx --with pyyaml --with pydantic pytest tests/ -v
```

No local Python venv is used — tests run via `uvx` with inline deps.

## Architecture

Two extraction paths, same output:

1. **URL flow**: Instagram URL → Instaloader fetches caption → Ollama extracts structured places
2. **Screenshot flow**: Uploaded images → Claude vision extracts structured places

Both produce an `ExtractionResult` (list of `Place` objects), previewed in the UI, then committed to the vault via GitHub API.

```
Browser (recs.marks.dk)
  │
  ▼
FastAPI backend (Docker)
  ├── POST /api/extract/url      → Instaloader + Ollama
  ├── POST /api/extract/images   → Claude vision
  ├── POST /api/commit           → GitHub PR
  └── GET  /api/health
```

## Key Files

| File | Purpose |
|---|---|
| `backend/models.py` | Pydantic models: `Place`, `Source`, `ExtractionResult`, `CommitRequest` |
| `backend/markdown_gen.py` | Generates Obsidian markdown from extraction results |
| `backend/github_commit.py` | Creates branch, commits files, opens PR via PyGithub |
| `backend/extractors/image_extractor.py` | Claude vision extraction (screenshots) |
| `backend/extractors/url_extractor.py` | Instaloader + Ollama extraction (URLs) |
| `backend/config.py` | Settings from environment variables |
| `backend/main.py` | FastAPI app and route handlers |
| `frontend/src/App.jsx` | React SPA entry point |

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

### Place Types → Vault Categories

The AI extractors infer a `type` for each place, which maps to the vault's category taxonomy:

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

Overview/collection notes always get `categories: - Travel`.

Unknown types default to `Restaurants`.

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
  - Travel
tags:
  - paris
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

The target vault has strict conventions (see its CLAUDE.md). Key rules for this app:

- `categories` must be from the taxonomy (Restaurants, Cafes, Hotels, Attractions, Cities, etc.)
- `url` uses list format: `url:\n  - https://...`
- Geographic values go in `country`/`city` fields or tags, never in categories
- Tags are lowercase (`paris`, `restaurant`, not `Paris`, `Restaurant`)
- Files go in `References/`

## Environment Variables

```
ANTHROPIC_API_KEY=...      # For Claude vision extraction
GITHUB_TOKEN=...           # Fine-grained PAT scoped to vault repo
GITHUB_REPO=...            # e.g. markhougaard/marks-obsidian-vault
VAULT_PLACES_PATH=References
OLLAMA_URL=http://...      # Ollama endpoint for URL extraction
OLLAMA_MODEL=llama3.2:3b
```
