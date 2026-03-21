import asyncio
from pathlib import Path

import httpx
from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from config import settings
from extractors.image_extractor import extract_from_images
from extractors.url_extractor import extract_from_url, extract_shortcode
from github_commit import create_pr
from models import CommitRequest, DuplicateCheckRequest
from vault_check import check_duplicates

app = FastAPI(title="Vault Recs")

STATIC_DIR = Path(__file__).parent / "static"


# --- API routes ---


@app.get("/api/health")
async def health():
    status = {"status": "ok", "ollama": False, "github": False, "claude": False}

    # Check Ollama
    try:
        async with httpx.AsyncClient(timeout=3) as client:
            r = await client.get(f"{settings.OLLAMA_URL}/api/tags")
            status["ollama"] = r.status_code == 200
    except Exception:
        pass

    # Check GitHub
    try:
        from github import Auth, Github

        g = Github(auth=Auth.Token(settings.GITHUB_TOKEN))
        repo = g.get_repo(settings.GITHUB_REPO)
        _ = repo.name
        status["github"] = True
    except Exception:
        pass

    # Check Claude (just verify key is set)
    status["claude"] = bool(settings.ANTHROPIC_API_KEY)

    return status


@app.post("/api/extract/url")
async def api_extract_url(body: dict):
    url = body.get("url", "")
    if not url:
        raise HTTPException(status_code=422, detail="URL is required")

    try:
        extract_shortcode(url)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))

    try:
        result = await extract_from_url(url)
        return result.model_dump()
    except RuntimeError as e:
        raise HTTPException(status_code=422, detail=str(e))


@app.post("/api/extract/images")
async def api_extract_images(
    images: list[UploadFile] = File(...),
    account: str = Form(""),
):
    if not images:
        raise HTTPException(status_code=422, detail="At least one image is required")
    if len(images) > 10:
        raise HTTPException(status_code=422, detail="Maximum 10 images allowed")

    allowed_types = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
    image_data = []
    for img in images:
        if img.content_type not in allowed_types:
            raise HTTPException(
                status_code=422,
                detail=f"Invalid file type: {img.content_type}. Allowed: PNG, JPG, WebP",
            )
        content = await img.read()
        if len(content) > 10 * 1024 * 1024:
            raise HTTPException(
                status_code=422, detail=f"File {img.filename} exceeds 10MB limit"
            )
        image_data.append((content, img.content_type))

    try:
        result = await extract_from_images(image_data, account)
        return result.model_dump()
    except Exception as e:
        raise HTTPException(status_code=502, detail=str(e))


@app.post("/api/check-duplicates")
async def api_check_duplicates(request: DuplicateCheckRequest):
    try:
        result = await asyncio.to_thread(
            check_duplicates, request.place_names, request.overview_title
        )
        return result.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/commit")
async def api_commit(request: CommitRequest):
    try:
        result = await asyncio.to_thread(create_pr, request)
        return result.model_dump()
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# --- Static file serving (SPA) ---

if STATIC_DIR.exists() and (STATIC_DIR / "assets").exists():
    app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")


@app.get("/{path:path}")
async def serve_spa(path: str):
    """Serve static files or fall back to index.html for SPA routing."""
    if not STATIC_DIR.exists():
        raise HTTPException(status_code=404, detail="Frontend not built")

    file_path = STATIC_DIR / path
    if path and file_path.exists() and file_path.is_file():
        return FileResponse(file_path)
    return FileResponse(STATIC_DIR / "index.html")
