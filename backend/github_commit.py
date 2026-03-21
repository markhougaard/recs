import hashlib
import time

from github import Auth, Github, GithubException, InputGitTreeElement
from slugify import slugify

from config import settings
from markdown_gen import category_for_place, generate_overview_markdown, generate_place_markdown
from models import CommitRequest, CommitResponse, ExtractionResult
from vault_check import normalize_name


def generate_branch_name(title: str) -> str:
    """Generate unique branch name: recs/{slug}-{4char-hash}."""
    slug = slugify(title, max_length=50)
    hash_input = f"{title}{time.time()}"
    short_hash = hashlib.md5(hash_input.encode()).hexdigest()[:4]
    return f"recs/{slug}-{short_hash}"


def create_pr(request: CommitRequest) -> CommitResponse:
    """Create a GitHub PR with the extracted places as a single commit."""
    g = Github(auth=Auth.Token(settings.GITHUB_TOKEN))
    repo = g.get_repo(settings.GITHUB_REPO)

    # Get default branch
    default_branch = repo.default_branch
    base_ref = repo.get_git_ref(f"heads/{default_branch}")
    base_sha = base_ref.object.sha

    # Create new branch
    branch_name = generate_branch_name(request.source.title)
    repo.create_git_ref(f"refs/heads/{branch_name}", base_sha)

    # Check which place files already exist (normalized for case/accent matching)
    places_path = settings.VAULT_PLACES_PATH
    existing_normalized = {}  # normalized stem -> original filename
    try:
        contents = repo.get_contents(places_path, ref=default_branch)
        if isinstance(contents, list):
            for c in contents:
                if c.name.endswith(".md"):
                    stem = c.name.removesuffix(".md")
                    existing_normalized[normalize_name(stem)] = c.name
    except GithubException:
        pass

    # Build ExtractionResult for markdown generation
    extraction = ExtractionResult(
        source=request.source,
        location=request.location,
        tags=request.tags,
        places=request.places,
    )

    files_created = []
    files_skipped = []
    tree_elements = []

    # Overview file
    overview_filename = f"{request.source.title}.md"
    overview_path = f"{places_path}/{overview_filename}"
    category = request.category
    overview_content = generate_overview_markdown(extraction, category=category)
    tree_elements.append(InputGitTreeElement(
        path=overview_path,
        mode="100644",
        type="blob",
        content=overview_content,
    ))
    files_created.append(overview_path)

    # Individual place files
    for place in request.places:
        filename = f"{place.name}.md"
        norm = normalize_name(place.name)
        if norm in existing_normalized:
            files_skipped.append(f"{places_path}/{existing_normalized[norm]}")
            continue

        file_path = f"{places_path}/{filename}"
        # Build per-place tags: location + place type
        place_tags = list(request.tags) + [place.type.lower().replace(" ", "-")]
        # Deduplicate
        place_tags = list(dict.fromkeys(place_tags))
        place_content = generate_place_markdown(place, place_tags, category=category)
        tree_elements.append(InputGitTreeElement(
            path=file_path,
            mode="100644",
            type="blob",
            content=place_content,
        ))
        files_created.append(file_path)

    # Create single commit with all files
    base_tree = repo.get_git_tree(base_sha)
    new_tree = repo.create_git_tree(tree_elements, base_tree)
    commit = repo.create_git_commit(
        message=f"Add {request.source.title}",
        tree=new_tree,
        parents=[repo.get_git_commit(base_sha)],
    )
    ref = repo.get_git_ref(f"heads/{branch_name}")
    ref.edit(commit.sha)

    # Create PR
    created_list = "\n".join(f"- `{f}`" for f in files_created)
    skipped_list = (
        "\n".join(f"- `{f}` (already exists)" for f in files_skipped)
        if files_skipped
        else "None"
    )

    pr_body = (
        f"## Source\n"
        f"Instagram: @{request.source.account}\n\n"
        f"## Files created\n{created_list}\n\n"
        f"## Files skipped\n{skipped_list}"
    )

    pr = repo.create_pull(
        title=f"Add {request.source.title}",
        body=pr_body,
        head=branch_name,
        base=default_branch,
    )

    return CommitResponse(
        pr_url=pr.html_url,
        files_created=files_created,
        files_skipped=files_skipped,
    )
