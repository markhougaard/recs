# Vault Recs — Instagram → Obsidian Pipeline

## What this is

A self-hosted web app at `recs.marks.dk` that lets me extract restaurant (and other place) recommendations from Instagram posts and commit them to my Obsidian vault as structured markdown files via GitHub PRs.

It handles two input types:
1. **URL-based** — paste an Instagram post URL, the backend fetches the caption via Instaloader, sends it to Ollama for structured extraction
2. **Screenshot-based** — upload 1–10 screenshots from an Instagram carousel, the backend sends them to the Claude API (Sonnet) for vision-based extraction

Both paths produce the same intermediate data structure, which is previewed in a simple UI where I can edit names/handles/descriptions before committing.

---

## Infrastructure context

- **VPS**: Hetzner CAX21 ARM64, Nuremberg. Ubuntu. Docker containers behind Caddy reverse proxy.
- **Domain**: `marks.dk` — DNS and Caddy already manage other subdomains. Add `recs.marks.dk`.
- **Ollama**: Believed to be running on the VPS. **Must be verified** — see Phase 0.
- **Vault repo**: `github.com/your-username/your-vault-repo` (private). Restaurant/place notes live in a folder — check the repo for the exact path convention.
- **Existing script**: There may be an `insta-to-obsidian` Python script on the VPS. **Must be found and tested** before reusing. If it doesn't work or can't be found, rebuild from scratch using the logic described below.

---

## Architecture

```
┌─────────────────────────────────────────────┐
│  Browser (phone/desktop)                    │
│  React SPA served by FastAPI                │
│  recs.marks.dk                              │
└──────────────┬──────────────────────────────┘
               │ API calls
               ▼
┌─────────────────────────────────────────────┐
│  FastAPI backend (Docker container)         │
│  Port 8100 (internal)                       │
│                                             │
│  POST /api/extract/url     — URL flow       │
│  POST /api/extract/images  — Screenshot flow│
│  POST /api/commit          — Create PR      │
│  GET  /api/health                           │
│                                             │
│  ┌─────────────┐  ┌──────────────────────┐  │
│  │ Instaloader │  │ Claude API (Sonnet)  │  │
│  │ (caption)   │  │ (vision extraction)  │  │
│  └──────┬──────┘  └──────────┬───────────┘  │
│         │                    │              │
│         ▼                    ▼              │
│  ┌─────────────┐                            │
│  │ Ollama      │  (caption → structured)    │
│  │ localhost   │                            │
│  └─────────────┘                            │
│                                             │
│  ┌──────────────────────────────────────┐   │
│  │ GitHub API (PyGithub)                │   │
│  │ Create branch, commit files, open PR │   │
│  └──────────────────────────────────────┘   │
└─────────────────────────────────────────────┘
```

### Why this split

- The SPA is static files served by FastAPI — one container, one port, one Caddy rule.
- Caddy proxies everything to the backend container and handles TLS + basic auth.
- Ollama runs on the host (must be verified), the backend connects via `http://host.docker.internal:11434` or the host network.
- The Claude API is called from the backend for vision tasks — requires my API key stored as an env var.
- GitHub operations use a personal access token (fine-grained, scoped to the vault repo).

---

## Data model

### Extraction result (intermediate JSON, returned by both extraction paths)

```json
{
  "source": {
    "type": "url | screenshots",
    "url": "https://instagram.com/p/...",
    "account": "service95",
    "title": "Dua Lipa Paris Recommendations"
  },
  "location": "Paris",
  "tags": ["paris", "restaurants"],
  "places": [
    {
      "name": "Early June",
      "handle": "earlyjuneparis",
      "description": "Wine bar near Canal St Martin with rotating travelling chefs",
      "neighborhood": "10th arrondissement"
    }
  ]
}
```

### Obsidian output format

**Overview page** (`{title}.md`):

```markdown
---
title: "{title}"
categories:
  - Personal
tags:
  - {city}
  - restaurants
created: "{date}"
modified: "{date}"
url:
  - https://www.instagram.com/{account}/
---

# {title}

1. [[{place.name}]] — {place.description}
2. [[{place.name}]] — {place.description}
...
```

**Individual place pages** (`{place.name}.md`), only created if the file doesn't already exist in the vault:

```markdown
---
title: "{place.name}"
url: https://www.instagram.com/{place.handle}/
categories:
  - Personal
tags:
  - {city}
  - restaurants
created: "{date}"
modified: "{date}"
---
```

**IMPORTANT**: The exact format above is a starting point. Phase 0 must inspect actual vault files and adjust the templates to match whatever is really there. The vault is the source of truth, not this document.

---

## Backend detail

### `POST /api/extract/url`

**Input**: `{ "url": "https://instagram.com/p/..." }`

**Flow**:
1. Use Instaloader to fetch caption and post metadata (owner username, shortcode)
2. Send caption to Ollama with a structured extraction prompt
3. The Ollama prompt should ask for JSON output with the fields in the data model above
4. Parse the JSON, return the extraction result

**Ollama prompt** (adapt from existing script if it works, otherwise use this):
```
You are extracting place recommendations from an Instagram post caption.
Return ONLY a JSON array of objects with these fields:
- "name": the real name of the place (not the Instagram handle)
- "handle": the Instagram handle mentioned (without @)
- "description": a brief description if provided
- "neighborhood": the neighborhood or area if mentioned

If no places are found, return an empty array.
Caption: {caption}
```

**Error handling**:
- If Instaloader fails (rate limit, private account), return 422 with a clear message suggesting screenshots instead
- If Ollama extraction returns empty, return the raw caption so I can see what went wrong

### `POST /api/extract/images`

**Input**: Multipart form with 1–10 image files + optional `account` field

**Flow**:
1. Accept uploaded images (PNG/JPG, max 10MB each)
2. Base64-encode each image
3. Send all images in a single Claude API call (Sonnet) with a vision extraction prompt
4. Parse the structured response, return the extraction result

**Claude prompt**:
```
These are screenshots from an Instagram post recommending restaurants/places.
Extract every place mentioned. For each, provide:
- "name": the place name as shown in the image
- "handle": the Instagram handle if visible (without @), or leave empty
- "description": the description or quote shown in the image
- "neighborhood": any location/area info visible

Return ONLY a JSON object with:
- "account": the Instagram account that posted (if visible)
- "title": a suggested title for this collection
- "location": the city these places are in
- "places": array of places as described above

Return raw JSON only, no markdown fencing.
```

**Error handling**:
- If Claude API fails, return 502 with the error
- If no places extracted, return the raw Claude response for debugging

### `POST /api/commit`

**Input**: The full extraction result (potentially edited by the user in the frontend)

```json
{
  "source": { "..." },
  "location": "Paris",
  "tags": ["paris", "restaurants"],
  "places": [ "..." ]
}
```

**Flow**:
1. Connect to GitHub API with PyGithub
2. Get the default branch (main/master)
3. Create a new branch: `recs/{slugified-title}-{short-hash}`
4. Check which place files already exist in the vault's restaurant folder
5. Create the overview markdown file
6. Create individual place markdown files (skip existing ones)
7. Create a single commit with all new files
8. Open a PR with a descriptive title and body
9. Return the PR URL

**Important details**:
- The branch name should be unique (append 4-char hash from timestamp)
- The PR body should list which files were created and which were skipped (already existed)
- File paths need to match the existing vault convention — look at where Simon Basballe files or other restaurant files live
- The commit message should be: `Add {title}` (e.g., "Add Dua Lipa Paris Recommendations")

### `GET /api/health`

Returns `{ "status": "ok", "ollama": true/false, "github": true/false, "claude": true/false }`

Check each dependency:
- Ollama: `GET http://{OLLAMA_URL}/api/tags` returns 200
- GitHub: PyGithub can authenticate and read the repo
- Claude: Anthropic client can be initialized (don't make an actual call, just confirm key is set)

---

## Frontend detail

### Design direction

Clean, utilitarian, slightly warm. Think: a notes app crossed with a command palette. Dark mode only (matches how I use my phone at night when scrolling Instagram). Monospace headers, proportional body text. Subtle transitions, no flashy animations. The whole thing should feel like a natural extension of Obsidian.

### Stack

- **React** (Vite build, static output)
- **Tailwind CSS** (utility classes only, dark palette)
- No component library — keep it minimal

### Layout

Single page, three states:

#### State 1: Input

Two input options, tabbed:

**URL tab**:
- Single text input for Instagram URL
- "Extract" button
- Helper text: "Paste an Instagram post URL"

**Screenshots tab**:
- Drag-and-drop area for images (or tap to select on mobile)
- Shows thumbnail previews of uploaded images
- Optional text field for source account name
- "Extract" button

Both show a loading indicator during extraction (it can take 10-20s for Ollama).

#### State 2: Preview & Edit

After extraction succeeds, show:

- **Source info** (editable): title, account, city, tags
- **Places list** (editable): each place as a card/row with:
  - Name (text input)
  - Handle (text input, with @ prefix shown)
  - Description (text input)
  - Delete button (×) to remove a place
- **"Add place"** button at the bottom to manually add entries
- **"Commit to vault"** button (prominent)
- **"Back"** button to return to input

The preview should make it very obvious what files will be created. Maybe show a small summary: "Will create 1 overview + 7 place notes"

#### State 3: Result

After commit succeeds:
- Show the PR URL as a clickable link
- "New extraction" button to start over

### Mobile UX priorities

- Touch targets at least 44px
- The drag-and-drop area should also work as a file picker on tap
- The editable fields should be comfortable to use on a phone keyboard
- The whole flow should work in under 60 seconds from opening the app

---

## Docker setup

### Dockerfile (backend)

```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    gcc \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

EXPOSE 8100
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8100"]
```

### requirements.txt

```
fastapi
uvicorn[standard]
python-multipart
instaloader
PyGithub
anthropic
httpx
python-slugify
pytest
pytest-asyncio
pytest-mock
```

### docker-compose.yml

```yaml
version: "3.8"
services:
  vault-recs:
    build: .
    container_name: vault-recs
    restart: unless-stopped
    ports:
      - "127.0.0.1:8100:8100"
    environment:
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}
      - GITHUB_TOKEN=${GITHUB_TOKEN}
      - GITHUB_REPO=your-username/your-vault-repo
      - OLLAMA_URL=http://host.docker.internal:11434
      - OLLAMA_MODEL=${OLLAMA_MODEL}
      - VAULT_PLACES_PATH=${VAULT_PLACES_PATH}
    extra_hosts:
      - "host.docker.internal:host-gateway"
    volumes:
      - ./frontend/dist:/app/static
```

### Caddy config addition

```
recs.marks.dk {
    basic_auth {
        mark $2a$14$... # bcrypt hash — generate with: caddy hash-password
    }
    reverse_proxy localhost:8100
}
```

FastAPI serves the SPA static files itself, so Caddy just proxies everything.

---

## Security considerations

- Behind Caddy basic auth — I'm the only user
- Generate the bcrypt hash: `caddy hash-password --plaintext 'mypassword'`
- ANTHROPIC_API_KEY and GITHUB_TOKEN live in `.env`, never in the image
- The `.env` file should be `chmod 600`

---

## Environment variables

| Variable | Description |
|----------|-------------|
| `ANTHROPIC_API_KEY` | Claude API key for vision extraction |
| `GITHUB_TOKEN` | Fine-grained PAT, scoped to vault repo (Contents: read/write, Pull requests: read/write) |
| `GITHUB_REPO` | `your-username/your-vault-repo` |
| `OLLAMA_URL` | `http://host.docker.internal:11434` |
| `OLLAMA_MODEL` | Model to use for caption extraction — **set after Phase 0 verification** |
| `VAULT_PLACES_PATH` | Folder path within the vault repo where place notes live — **set after Phase 0 verification** |

---

## Build plan (for Claude Code session)

### Phase 0: Reconnaissance & Dependency Verification (15 min)

This phase is **critical**. Do not proceed to Phase 1 until every dependency is verified as actually working. Assumptions about existing infrastructure have burned us before — do not trust that anything works until you've seen it with your own eyes.

#### 0.1 Vault repo structure

```bash
gh repo clone your-username/your-vault-repo --depth 1
find your-vault-repo -name "Early June.md" -o -name "Simon Basballe*" -o -name "Montezuma*"
```

- Confirm the exact folder where restaurant/place notes live
- Note the folder path — this becomes `VAULT_PLACES_PATH`
- Open 2-3 existing restaurant files and confirm they match the expected frontmatter format (title, url, categories, tags, created, modified)
- **If the format differs from what's in this doc, update the markdown_gen templates to match what's actually in the vault.** The vault is the source of truth, not this document.

#### 0.2 Ollama

```bash
# Is it running?
curl -s http://localhost:11434/api/tags | jq .

# If not running, check if it's installed
which ollama
systemctl status ollama

# If installed but stopped, start it
sudo systemctl start ollama
```

- Note which models are pulled. Pick the best available for structured JSON extraction (prefer an instruction-tuned model).
- **Test the actual extraction** — don't just check if Ollama responds. Verify it can produce clean, parseable JSON:

```bash
curl -s http://localhost:11434/api/generate -d '{
  "model": "MODEL_NAME_HERE",
  "prompt": "You are extracting place recommendations from an Instagram post caption.\nReturn ONLY a JSON array of objects with these fields:\n- \"name\": the real name of the place\n- \"handle\": the Instagram handle (without @)\n- \"description\": a brief description\n\nCaption: Some things to eat in Copenhagen pt. 5\n1. Sizzling duck @restaurant.royalgarden\n2. BLT sandwich @abrikos.cph\n3. Onigiri @come.rice.kitchen",
  "stream": false
}' | jq -r '.response'
```

- Try to `json.loads()` the response. If it fails, try:
  - Stripping markdown fences
  - A different prompt phrasing
  - A different model
- **Run the test 3 times** to check consistency. If the model produces valid JSON 2/3 times or fewer, it's not reliable enough — note this.
- **Record the working model name** — this becomes `OLLAMA_MODEL`
- If Ollama is not installed or no suitable model produces reliable JSON, **fall back to using the Claude API for both extraction paths** (captions and screenshots). Update the url_extractor to call Claude instead of Ollama. This is more expensive but eliminates a flaky dependency. Document this decision.

#### 0.3 Instaloader

```bash
pip3 show instaloader 2>/dev/null || pip show instaloader 2>/dev/null
```

- If installed, **test it against a real post**:

```bash
python3 -c "
import instaloader
L = instaloader.Instaloader()
try:
    post = instaloader.Post.from_shortcode(L.context, 'DVJtcxBDBO5')
    print('SUCCESS')
    print('Owner:', post.owner_username)
    print('Caption length:', len(post.caption or ''))
    print('Caption preview:', (post.caption or '')[:200])
except Exception as e:
    print('FAILED:', type(e).__name__, str(e))
"
```

- If this fails with a login wall, rate limit, or 401 error, **document that Instaloader is currently unreliable**. The app must handle this gracefully:
  - Show a clear error message in the UI: "Instagram blocked the request — use screenshots instead"
  - Make the Screenshots tab the default/prominent option in the UI
  - The URL tab should still exist but with a warning that it may not work
- If Instaloader isn't installed at all, it'll be installed via requirements.txt in the Docker build. But **still test it from within the container** in Phase 4.
- **Try 2-3 different post shortcodes** to get a sense of whether it works reliably or only sometimes.

#### 0.4 Caddy configuration

```bash
# Find the Caddyfile
cat /etc/caddy/Caddyfile 2>/dev/null || find / -name "Caddyfile" 2>/dev/null

# Check existing subdomain patterns for marks.dk
grep -A5 "marks.dk" /etc/caddy/Caddyfile
```

- Understand how other subdomains are configured (TLS, auth patterns, proxy targets)
- **Check DNS before building** — if `recs.marks.dk` doesn't resolve yet, the DNS record needs adding now so it propagates while we build:

```bash
dig recs.marks.dk +short
```

- If DNS is managed via Cloudflare or another provider, note that — we may need to add the record manually (outside Claude Code's reach) and the user should be told immediately.

#### 0.5 Existing insta-to-obsidian script

```bash
find /home -name "insta_extract*" -o -name "insta-to-obsidian*" -o -name "insta_to_obsidian*" 2>/dev/null
find /opt -name "insta_extract*" -o -name "insta-to-obsidian*" 2>/dev/null
find /root -name "insta_extract*" -o -name "insta-to-obsidian*" 2>/dev/null
```

- If found:
  - Read the source and check if it runs without errors
  - Check if its Ollama prompt is better than the one in this doc
  - Check if its Instaloader usage has any session handling or workarounds
  - If it's clean and working, extract useful functions. If it's broken or messy, **start fresh** — don't waste time debugging old code.
- If not found, that's fine — build fresh from the specs in this doc.

#### 0.6 GitHub API access

```bash
# Test the PAT token if it exists
if [ -n "$GITHUB_TOKEN" ]; then
  curl -H "Authorization: token $GITHUB_TOKEN" \
    https://api.github.com/repos/your-username/your-vault-repo \
    -s | jq '{name: .name, default_branch: .default_branch, private: .private}'
else
  echo "GITHUB_TOKEN not set — user needs to create a fine-grained PAT"
fi
```

- If no token exists yet, **stop and tell the user** they need to create a fine-grained PAT at https://github.com/settings/tokens with:
  - Repository access: `your-username/your-vault-repo` only
  - Permissions: Contents (read/write), Pull requests (read/write)
- Also verify write access by listing branches:
  ```bash
  curl -H "Authorization: token $GITHUB_TOKEN" \
    https://api.github.com/repos/your-username/your-vault-repo/branches \
    -s | jq '.[].name'
  ```

#### 0.7 Anthropic API key

```bash
if [ -n "$ANTHROPIC_API_KEY" ]; then
  # Quick test — just check the key format looks right (sk-ant-...)
  echo "Key set, starts with: ${ANTHROPIC_API_KEY:0:7}..."
  # Optionally test with a tiny API call
  curl -s https://api.anthropic.com/v1/messages \
    -H "x-api-key: $ANTHROPIC_API_KEY" \
    -H "content-type: application/json" \
    -H "anthropic-version: 2023-06-01" \
    -d '{"model":"claude-sonnet-4-20250514","max_tokens":10,"messages":[{"role":"user","content":"Hi"}]}' \
    | jq '.type'
  # Should return "message" if the key works
else
  echo "ANTHROPIC_API_KEY not set"
fi
```

#### 0.8 Phase 0 Summary — MANDATORY CHECKPOINT

Before proceeding, produce this checklist and **show it to the user**:

```
DEPENDENCY STATUS:
[ ] Vault places path: _______________
[ ] Vault frontmatter format: matches spec / DIFFERS (describe)
[ ] Ollama running: yes / no
[ ] Ollama model: _______________
[ ] Ollama JSON extraction: reliable / flaky / not working → fallback to Claude
[ ] Instaloader: working / unreliable / not installed
[ ] Caddy config location: _______________
[ ] DNS for recs.marks.dk: resolving / NEEDS ADDING
[ ] Existing script: found & usable / found & broken / not found
[ ] GitHub token: working (read+write verified) / needs creating
[ ] Anthropic API key: working / needs setting

PLAN ADJUSTMENTS:
- Caption extraction via: Ollama / Claude API (if Ollama failed)
- URL extraction default: URL tab / Screenshots tab (if Instaloader unreliable)
- Blockers requiring user action: _______________
```

**Do not proceed until this checklist is filled out and any blockers are resolved.**

---

### Phase 1: Backend core (30 min)

Create the project structure:

```
vault-recs/
├── backend/
│   ├── main.py              # FastAPI app, routes, static mount
│   ├── extractors/
│   │   ├── __init__.py
│   │   ├── url_extractor.py  # Instaloader + Ollama (or Claude fallback)
│   │   └── image_extractor.py # Claude API vision pipeline
│   ├── github_commit.py      # GitHub PR creation logic
│   ├── models.py             # Pydantic models for request/response
│   ├── markdown_gen.py       # Generate Obsidian markdown from data model
│   ├── config.py             # Settings from env vars
│   ├── requirements.txt
│   └── Dockerfile
├── tests/                    # Test suite (Phase 2)
│   ├── conftest.py
│   ├── test_models.py
│   ├── test_markdown_gen.py
│   ├── test_url_extractor.py
│   ├── test_image_extractor.py
│   ├── test_github_commit.py
│   ├── test_api_routes.py
│   └── fixtures/
│       ├── sample_caption.txt
│       ├── sample_extraction.json
│       ├── sample_screenshot.png
│       ├── sample_vault_overview.md
│       └── sample_vault_place.md
├── frontend/                 # React app (Phase 3)
├── docker-compose.yml
└── .env.example
```

Build order:
1. `config.py` — load env vars with sensible defaults
2. `models.py` — Pydantic models: `Place`, `Source`, `ExtractionResult`, `CommitRequest`, `CommitResponse`
3. `markdown_gen.py` — functions to generate overview and place markdown strings, **using the exact format observed in Phase 0** from existing vault files
4. `extractors/url_extractor.py` — Instaloader fetch + Ollama extraction (or Claude fallback if Ollama failed verification)
5. `extractors/image_extractor.py` — Claude API vision extraction
6. `github_commit.py` — create branch, check existing files, commit, open PR
7. `main.py` — wire up routes, static files, CORS

---

### Phase 2: Automated Test Suite (25 min)

**This phase must complete and all unit tests must pass before any deployment or frontend work.** The test suite has two tiers:

- **Unit tests** (`pytest -m "not live"`) — all mocked, no network, must always pass
- **Live integration tests** (`pytest -m "live"`) — hit real Ollama/Claude/GitHub, should pass but Ollama/Instaloader failures are acceptable if the fallback path works

#### Test fixtures (`tests/fixtures/`)

Create these before writing tests:

- `sample_caption.txt` — a real Instagram caption with place recommendations (copy from the evahurtigkarl Copenhagen post or similar)
- `sample_extraction.json` — the expected ExtractionResult JSON for that caption
- `sample_screenshot.png` — one of the Service95 screenshots (copy from uploaded files)
- `sample_vault_overview.md` — expected overview page markdown (based on Phase 0 observed format)
- `sample_vault_place.md` — expected place page markdown (based on Phase 0 observed format)

#### 2.1 Unit tests — models & validation (`test_models.py`)

```python
def test_place_model_valid():
    """Place with all fields should serialize correctly."""

def test_place_model_minimal():
    """Place with only name should be valid — handle/description default to empty."""

def test_extraction_result_roundtrip():
    """ExtractionResult should serialize to JSON and back without data loss."""

def test_source_type_validation():
    """Source type must be 'url' or 'screenshots' — anything else raises ValidationError."""

def test_commit_request_rejects_empty_places():
    """A commit request with zero places should fail validation."""

def test_place_handle_strips_at_symbol():
    """If someone passes '@earlyjuneparis', the model should strip to 'earlyjuneparis'."""
```

#### 2.2 Unit tests — markdown generation (`test_markdown_gen.py`)

```python
def test_overview_markdown_has_frontmatter():
    """Overview page should start with --- delimited YAML frontmatter."""

def test_overview_markdown_has_wikilinks():
    """Every place in the extraction should appear as [[Place Name]] in the body."""

def test_overview_markdown_escapes_yaml_special_chars():
    """Titles with colons, quotes, or # should not break YAML parsing."""

def test_overview_markdown_includes_descriptions():
    """Each wikilink should be followed by — and the place description."""

def test_place_markdown_has_instagram_url():
    """Place page should have url field with https://www.instagram.com/{handle}/."""

def test_place_markdown_no_handle_omits_url():
    """Place without handle should not have a url field at all."""

def test_place_markdown_matches_vault_format():
    """Generated place markdown must match the format observed in actual vault files.
    Compare against sample_vault_place.md fixture (ignoring date fields)."""

def test_overview_markdown_matches_vault_format():
    """Generated overview markdown must match the format observed in actual vault files.
    Compare against sample_vault_overview.md fixture (ignoring date fields)."""

def test_markdown_gen_uses_correct_date_format():
    """Dates should be in YYYY-MM-DD format (matching vault convention)."""

def test_markdown_gen_handles_accented_characters():
    """Names like 'Café Résumé' should appear correctly in markdown."""
```

#### 2.3 Unit tests — URL extractor (`test_url_extractor.py`)

```python
def test_extract_shortcode_from_standard_url():
    """'https://www.instagram.com/p/DVJtcxBDBO5/' → 'DVJtcxBDBO5'"""

def test_extract_shortcode_from_url_with_params():
    """'https://instagram.com/p/DVJtcxBDBO5/?img_index=3' → 'DVJtcxBDBO5'"""

def test_extract_shortcode_rejects_non_instagram():
    """Non-Instagram URLs should raise ValueError."""

def test_parse_ollama_response_clean_json():
    """Parse a clean JSON array response."""

def test_parse_ollama_response_markdown_fenced():
    """Handle JSON wrapped in ```json ... ``` fences."""

def test_parse_ollama_response_with_preamble():
    """Extract JSON even when Ollama adds explanatory text before it."""

def test_parse_ollama_response_empty_array():
    """Empty JSON array should return empty list."""

def test_parse_ollama_response_garbage():
    """Unparseable response should return empty list, not crash."""

def test_parse_ollama_response_partial_fields():
    """Places missing optional fields (description, neighborhood) should still parse."""

def test_instaloader_fetch_mocked(mocker):
    """Mock Instaloader and verify caption + owner extraction."""

def test_instaloader_failure_returns_clear_error(mocker):
    """When Instaloader raises, the extractor should return a structured error, not crash."""
```

#### 2.4 Unit tests — image extractor (`test_image_extractor.py`)

```python
def test_build_claude_messages_single_image():
    """Single image should produce message with 1 image block + 1 text block."""

def test_build_claude_messages_multiple_images():
    """Multiple images should all appear as separate image blocks in one message."""

def test_build_claude_messages_with_account():
    """If account is provided, it should appear in the text prompt."""

def test_parse_claude_response_clean_json():
    """Parse well-formed Claude JSON response into ExtractionResult."""

def test_parse_claude_response_markdown_fenced():
    """Handle Claude wrapping response in ```json fences."""

def test_parse_claude_response_missing_optional_fields():
    """Places missing neighborhood or handle should still parse."""

def test_parse_claude_response_garbage():
    """Unparseable Claude response should raise a clear error."""
```

#### 2.5 Unit tests — GitHub commit logic (`test_github_commit.py`)

```python
def test_generate_branch_name_format():
    """Branch name should be recs/{slugified-title}-{4char-hash}."""

def test_generate_branch_name_uniqueness():
    """Two calls with same title should produce different branch names."""

def test_generate_branch_name_special_chars():
    """Accented characters and symbols should be slugified cleanly."""

def test_build_commit_files_skips_existing():
    """If a place file already exists in vault, it should not be in the commit."""

def test_build_commit_files_includes_overview():
    """Overview file should always be created."""

def test_build_commit_files_correct_paths():
    """File paths should use VAULT_PLACES_PATH prefix."""

def test_build_commit_files_no_existing():
    """When no files exist, all places + overview should be in commit."""

def test_pr_body_lists_created_files():
    """PR body should list all created files."""

def test_pr_body_lists_skipped_files():
    """PR body should mention files skipped because they already exist."""

def test_pr_body_mentions_source():
    """PR body should reference the Instagram source account."""
```

#### 2.6 API route tests (`test_api_routes.py`)

```python
def test_health_endpoint(client):
    """GET /api/health returns 200 with dependency status."""

def test_extract_url_valid(client, mocker):
    """POST /api/extract/url with valid URL returns 200 + extraction result."""

def test_extract_url_invalid_url(client):
    """POST /api/extract/url with non-Instagram URL returns 422."""

def test_extract_url_missing_body(client):
    """POST /api/extract/url with no body returns 422."""

def test_extract_images_valid(client, mocker):
    """POST /api/extract/images with images returns 200 + extraction result."""

def test_extract_images_no_files(client):
    """POST /api/extract/images with no files returns 422."""

def test_extract_images_too_many(client):
    """POST /api/extract/images with >10 files returns 422."""

def test_extract_images_wrong_type(client):
    """POST /api/extract/images with non-image file returns 422."""

def test_commit_valid(client, mocker):
    """POST /api/commit with valid data returns 200 + PR URL."""

def test_commit_empty_places(client):
    """POST /api/commit with empty places array returns 422."""

def test_commit_missing_title(client):
    """POST /api/commit with missing source.title returns 422."""
```

#### 2.7 Live integration tests (marked `@pytest.mark.live`)

```python
@pytest.mark.live  # only runs when deps available
def test_ollama_extraction_live():
    """Send real caption to Ollama, verify structured JSON output with ≥3 places."""

@pytest.mark.live
def test_ollama_json_consistency():
    """Run the same extraction 3 times. At least 2/3 should produce identical place counts."""

@pytest.mark.live
def test_claude_vision_extraction_live():
    """Send real screenshot to Claude API, verify ≥1 place extracted."""

@pytest.mark.live
def test_github_repo_read_access():
    """Verify token can read the vault repo."""

@pytest.mark.live
def test_github_branch_create_delete():
    """Create a test branch, verify it exists, delete it. Proves write access."""

@pytest.mark.live
def test_instaloader_fetch_live():
    """Fetch a real public Instagram post caption. May fail due to rate limits."""
```

#### 2.8 conftest.py — shared fixtures and helpers

```python
import os, json, pytest, time
from pathlib import Path
from fastapi.testclient import TestClient

FIXTURES = Path(__file__).parent / "fixtures"

@pytest.fixture
def client():
    from main import app
    return TestClient(app)

def load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()

def load_fixture_bytes(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()

def load_fixture_json(name: str) -> dict:
    return json.loads(load_fixture(name))

def load_fixture_as_extraction_result(name: str):
    from models import ExtractionResult
    return ExtractionResult(**load_fixture_json(name))

def ollama_available() -> bool:
    try:
        import httpx
        r = httpx.get(
            os.environ.get("OLLAMA_URL", "http://localhost:11434") + "/api/tags",
            timeout=3
        )
        return r.status_code == 200
    except Exception:
        return False

def anthropic_key_available() -> bool:
    return bool(os.environ.get("ANTHROPIC_API_KEY"))

def github_token_available() -> bool:
    return bool(os.environ.get("GITHUB_TOKEN"))
```

#### Running the test suite

```bash
# Unit tests only (no network, fast) — MUST ALL PASS
pytest tests/ -v -m "not live"

# Live integration tests (needs Ollama, Claude API, GitHub)
pytest tests/ -v -m "live"

# Everything
pytest tests/ -v

# With coverage report
pytest tests/ -v --cov=backend --cov-report=term-missing
```

**Gate rule**: ALL unit tests (`-m "not live"`) must pass before proceeding to Phase 3. Live tests should pass, but failures in Ollama or Instaloader live tests are acceptable if the fallback path (Claude API / screenshots) works.

---

### Phase 3: Frontend (25 min)

1. Scaffold with Vite: `npm create vite@latest frontend -- --template react`
2. Install Tailwind
3. Build the three-state UI:
   - `App.jsx` — state machine (input → preview → result)
   - `InputPanel.jsx` — URL input + image upload with drag-and-drop
   - `PreviewPanel.jsx` — editable extraction result
   - `ResultPanel.jsx` — PR link + reset button
4. Dark mode styling with Tailwind
5. Build: `npm run build` → outputs to `frontend/dist/`

---

### Phase 4: Docker + Deployment (15 min)

1. Create `Dockerfile` and `docker-compose.yml`
2. Create `.env` file with real values from Phase 0 findings
3. Build and start: `docker compose up -d --build`
4. **Run the full test suite inside the container** to verify the Docker environment:
   ```bash
   docker compose exec vault-recs pytest tests/ -v -m "not live"
   docker compose exec vault-recs pytest tests/ -v -m "live"
   ```
5. Fix any failures caused by Docker networking (e.g. Ollama URL, host.docker.internal)
6. Update Caddy config to add `recs.marks.dk` with basic auth
7. Reload Caddy: `caddy reload`
8. Verify TLS: `curl -I https://recs.marks.dk` (should get 401 Unauthorized)
9. Verify with auth: `curl -u mark:password https://recs.marks.dk/api/health`

---

### Phase 5: End-to-end Smoke Test (10 min)

Before declaring victory, run through these manually **from the actual phone**:

1. Open `recs.marks.dk` in Safari/Chrome, authenticate
2. **URL flow** (if Instaloader passed verification): paste a known Instagram URL, verify extraction produces correct places, review the preview, but **don't commit yet**
3. **Screenshot flow**: upload 2-3 of the Service95 screenshots, verify extraction produces the correct restaurant names and handles
4. **Edit flow**: in the preview, rename a place, delete one, add a new one manually — verify the changes stick
5. **Commit flow**: using the screenshot extraction, hit commit, verify a PR appears on GitHub with the correct files, correct folder path, and correct markdown format
6. **Error flow**: paste a broken URL (e.g. `https://instagram.com/p/DOESNOTEXIST`), verify the error is clear and you can recover without refreshing
7. **Close and clean up**: close the test PR on GitHub, delete the test branch

---

### Phase 6: Polish (10 min, if time remains)

1. Add loading states with skeleton UI or spinner
2. Improve error messages based on smoke test observations
3. Add a "copy Claude Code command" button on the result screen as a fallback
4. Ensure mobile keyboard doesn't obscure inputs

### Phase 7: Optional enhancements (future sessions)

1. **Handle lookup**: After extraction, verify Instagram handles resolve. Flag unverified in preview.
2. **Duplicate detection**: Check vault for existing files before showing preview. Show "already in vault" badges.
3. **Auto-merge option**: "Commit & merge" button for trusted extractions.
4. **Instaloader session**: Cache Instagram session cookie in a Docker volume to avoid rate limits.
5. **History**: SQLite tracking past extractions, shown on main page.

---

## Key decisions and rationale

**Why FastAPI over a simpler framework?**
Pydantic models make the request/response contracts explicit. Multipart file upload handling is solid. Async support means the long Ollama/Claude calls don't block.

**Why not Ollama for vision too?**
The vision models available locally (LLaVA etc.) on an ARM64 with limited resources aren't reliable enough for structured extraction from Instagram screenshots. Claude Sonnet is cheap (~$0.01 per extraction) and much more accurate. Ollama is fine for text-only caption extraction — if it passes verification.

**Why a PR instead of direct commit?**
Safety net. If the extraction is wrong, I can close the PR. Also, it integrates with the existing workflow (I've been using PRs for vault additions via Claude Code).

**Why basic auth instead of something fancier?**
I'm the only user. Caddy basic auth is one line of config. No need for OAuth, sessions, or tokens.

**Why serve static files from FastAPI?**
One container, one port, one Caddy rule. Simpler to deploy and maintain.

**Why test before deploy?**
Every external dependency (Ollama, Instaloader, GitHub API, Claude API) can fail in surprising ways. The test suite catches broken assumptions before they become 20-minute debugging sessions during deployment. Mocked tests verify the logic; live tests verify the infrastructure.

**Why verify everything in Phase 0?**
We've built plans around "Ollama is running" and "Instaloader works" before. If they don't, the whole architecture needs adjusting (e.g. Claude fallback for captions). Better to know in minute 5 than minute 60.