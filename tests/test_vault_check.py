from vault_check import classify_match, normalize_name


def test_normalize_name_lowercase():
    assert normalize_name("Royal Garden") == "royal garden"


def test_normalize_name_strips_accents():
    assert normalize_name("Café Résumé") == "cafe resume"


def test_normalize_name_all_caps():
    assert normalize_name("JARDIN DES TUILERIES") == "jardin des tuileries"


def test_normalize_name_whitespace():
    assert normalize_name("  Test  ") == "test"


def test_classify_match_exact():
    existing = {"royal garden": "Royal Garden.md"}
    status, match = classify_match("Royal Garden", existing)
    assert status == "in_vault"
    assert match == "Royal Garden.md"


def test_classify_match_case_insensitive():
    existing = {"royal garden": "Royal Garden.md"}
    status, match = classify_match("royal garden", existing)
    assert status == "in_vault"
    assert match == "Royal Garden.md"


def test_classify_match_accent_insensitive():
    existing = {"cafe resume": "Café Résumé.md"}
    status, match = classify_match("Cafe Resume", existing)
    assert status == "in_vault"
    assert match == "Café Résumé.md"


def test_classify_match_comma_stripped():
    existing = {"brand, austria": "Brand, Austria.md"}
    status, match = classify_match("Brand", existing)
    assert status == "similar"
    assert match == "Brand, Austria.md"


def test_classify_match_comma_stripped_short_name_no_match():
    """Names shorter than 4 chars should not fuzzy match to avoid false positives."""
    existing = {"le cinq, paris": "Le Cinq, Paris.md"}
    status, match = classify_match("Le", existing)
    assert status == "new"


def test_classify_match_new():
    existing = {"royal garden": "Royal Garden.md"}
    status, match = classify_match("Totally New Place", existing)
    assert status == "new"
    assert match is None


def test_classify_match_empty_existing():
    status, match = classify_match("Anything", {})
    assert status == "new"
    assert match is None
