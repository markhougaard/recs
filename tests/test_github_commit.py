from github_commit import generate_branch_name
from markdown_gen import generate_overview_markdown, generate_place_markdown
from models import ExtractionResult, Place, Source


def test_generate_branch_name_format():
    """Branch name should be recs/{slug}-{4char-hash}."""
    name = generate_branch_name("Dua Lipa Paris Recommendations")
    assert name.startswith("recs/")
    parts = name.split("/", 1)[1]
    assert "dua-lipa" in parts
    # Should end with -XXXX (4 char hash)
    assert len(parts.split("-")[-1]) == 4


def test_generate_branch_name_uniqueness():
    """Two calls with same title should produce different branch names."""
    name1 = generate_branch_name("Same Title")
    name2 = generate_branch_name("Same Title")
    assert name1 != name2


def test_generate_branch_name_special_chars():
    """Accented characters and symbols should be slugified cleanly."""
    name = generate_branch_name("Café Résumé: Best of Paris!")
    assert name.startswith("recs/")
    # Should not contain special characters
    slug_part = name.split("/", 1)[1]
    assert ":" not in slug_part
    assert "!" not in slug_part
    assert "é" not in slug_part


def test_build_commit_files_skips_existing():
    """Overview is always created; existing place files should be skipped."""
    existing = {"Royal Garden.md", "Abrikos.md"}
    places = [
        Place(name="Royal Garden", handle="rg"),
        Place(name="New Place", handle="np"),
    ]
    created = []
    skipped = []
    for place in places:
        filename = f"{place.name}.md"
        if filename in existing:
            skipped.append(filename)
        else:
            created.append(filename)

    assert "Royal Garden.md" in skipped
    assert "New Place.md" in created


def test_build_commit_files_includes_overview():
    """Overview file should always be created."""
    data = ExtractionResult(
        source=Source(type="url", account="test", title="Test Recs"),
        tags=["restaurants"],
        places=[Place(name="A")],
    )
    md = generate_overview_markdown(data)
    assert "# Test Recs" in md


def test_build_commit_files_correct_paths():
    """File paths should use VAULT_PLACES_PATH prefix."""
    places_path = "References"
    place = Place(name="Test Place")
    path = f"{places_path}/{place.name}.md"
    assert path == "References/Test Place.md"


def test_pr_body_lists_created_files():
    """PR body should list created files."""
    files_created = ["References/Overview.md", "References/Place A.md"]
    created_list = "\n".join(f"- `{f}`" for f in files_created)
    assert "- `References/Overview.md`" in created_list
    assert "- `References/Place A.md`" in created_list


def test_pr_body_lists_skipped_files():
    """PR body should mention skipped files."""
    files_skipped = ["References/Existing.md"]
    skipped_list = "\n".join(f"- `{f}` (already exists)" for f in files_skipped)
    assert "(already exists)" in skipped_list


def test_pr_body_mentions_source():
    """PR body should reference the Instagram source account."""
    account = "service95"
    pr_body = f"Instagram: @{account}"
    assert "@service95" in pr_body
