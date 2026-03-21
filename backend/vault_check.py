import unicodedata

from github import Auth, Github

from config import settings
from models import DuplicateCheckResponse, DuplicateInfo


def normalize_name(name: str) -> str:
    """Normalize a name for comparison: strip accents, lowercase, strip whitespace."""
    nfkd = unicodedata.normalize("NFD", name)
    stripped = "".join(c for c in nfkd if not unicodedata.combining(c))
    return stripped.lower().strip()


def fetch_vault_files() -> list[str]:
    """Fetch list of .md filenames in the vault's places folder."""
    g = Github(auth=Auth.Token(settings.GITHUB_TOKEN))
    repo = g.get_repo(settings.GITHUB_REPO)
    try:
        contents = repo.get_contents(settings.VAULT_PLACES_PATH, ref=repo.default_branch)
        if isinstance(contents, list):
            return [c.name for c in contents if c.name.endswith(".md")]
    except Exception:
        pass
    return []


def classify_match(
    name: str, existing_normalized: dict[str, str]
) -> tuple[str, str | None]:
    """Classify a place name against existing vault files.

    existing_normalized: dict mapping normalized name (without .md) to original filename.
    Returns (status, matched_filename) where status is "in_vault", "similar", or "new".
    """
    norm = normalize_name(name)

    # Exact normalized match
    if norm in existing_normalized:
        return ("in_vault", existing_normalized[norm])

    # Comma-stripped match: "Brand" matches "Brand, Austria"
    for existing_norm, existing_file in existing_normalized.items():
        # Check if existing file's pre-comma part matches our name
        if "," in existing_file:
            before_comma = existing_file.removesuffix(".md").split(",")[0].strip()
            if normalize_name(before_comma) == norm and len(norm) >= 4:
                return ("similar", existing_file)
        # Check if our name's pre-comma part matches existing
        if "," in name:
            before_comma = name.split(",")[0].strip()
            if normalize_name(before_comma) == existing_norm and len(existing_norm) >= 4:
                return ("similar", existing_file)

    return ("new", None)


def check_duplicates(
    place_names: list[str], overview_title: str
) -> DuplicateCheckResponse:
    """Check place names and overview title against existing vault files."""
    vault_files = fetch_vault_files()

    # Build normalized lookup: normalized stem -> original filename
    existing_normalized = {}
    for f in vault_files:
        stem = f.removesuffix(".md")
        existing_normalized[normalize_name(stem)] = f

    # Classify each place
    places = []
    for name in place_names:
        status, match = classify_match(name, existing_normalized)
        places.append(DuplicateInfo(name=name, status=status, existing_file=match))

    # Classify overview title
    title_status, title_match = classify_match(overview_title, existing_normalized)
    overview = DuplicateInfo(
        name=overview_title, status=title_status, existing_file=title_match
    )

    return DuplicateCheckResponse(places=places, overview=overview)
