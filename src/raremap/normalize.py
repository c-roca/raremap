"""Clean free-text disease labels before searching for them.

Normalisation only makes labels easier to match. The original label is always
kept in the output (``input_label``), so nothing is lost.
"""

from __future__ import annotations

import re

# Phrases that are frequent in rare-cancer lists but rarely appear in ontology
# labels. Keep this list small and documented: every entry is a curation decision.
PHRASE_REPLACEMENTS: dict[str, str] = {
    "with variants": "",
    "nasal cavity and sinuses": "nasal cavity and paranasal sinuses",
    "tumours": "tumors",
    "tumour": "tumor",
}

# Abbreviations that should be expanded. Match whole words only.
ABBREVIATIONS: dict[str, str] = {
    "scc": "squamous cell carcinoma",
    "gct": "granulosa cell tumor",
    "gist": "gastrointestinal stromal tumor",
    "mpnst": "malignant peripheral nerve sheath tumor",
}


def normalize_label(label: str) -> str:
    """Return a cleaned, lower-case version of ``label``.

    >>> normalize_label("  Squamous cell carcinoma WITH VARIANTS of nasal cavity and sinuses ")
    'squamous cell carcinoma of nasal cavity and paranasal sinuses'
    >>> normalize_label("Adult GCT")
    'adult granulosa cell tumor'
    """
    text = label.strip().lower()
    text = text.replace(" ", " ")  # non-breaking spaces from Excel/PDF
    for old, new in PHRASE_REPLACEMENTS.items():
        text = text.replace(old, new)
    for abbr, full in ABBREVIATIONS.items():
        text = re.sub(rf"\b{re.escape(abbr)}\b", full, text)
    text = re.sub(r"\s+", " ", text)
    return text.strip(" ,;")


def split_codes(value: object, separators: str = ";,") -> list[str]:
    """Split a cell that may hold several codes ("C30.0;C31", "C30.0, C31").

    Empty cells, NaN and placeholders such as "-" return an empty list.

    >>> split_codes("C30.0; C31")
    ['C30.0', 'C31']
    >>> split_codes("-")
    []
    """
    if value is None:
        return []
    text = str(value).strip()
    if text in {"", "-", "nan", "NaN", "None"}:
        return []
    parts = re.split(f"[{re.escape(separators)}]", text)
    return [p.strip() for p in parts if p.strip()]
