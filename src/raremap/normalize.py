"""Clean free-text disease labels before searching for them.

Normalisation only makes labels easier to match. The original label is always
kept in the output (``input_label``), so nothing is lost.

Two cleaned forms are produced (``clean_label``):

normalized_label
    The label with its meaning kept: Unicode NFKC, typo fixes, US spelling,
    known abbreviations expanded, "with variants" removed, "NOS" written
    as ", NOS"; then lower case and single spaces.
search_label
    The normalized label without qualifiers that ontology labels rarely
    carry: ", nos" and "≠ net" (the latter also flags the row).

Every content change is logged as (field, original, fixed, rule), with the
whole label before and after the rule. Lower case and spacing are
formatting and are not logged. Labels with unbalanced brackets are flagged.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

# Whole-word spelling mistakes found in the RARECAREnet list.
TYPOS: dict[str, str] = {
    "epitelial": "epithelial",
    "intraepatic": "intrahepatic",
    "carinoma": "carcinoma",
    "transitionalcell": "transitional cell",
    "anaplstic": "anaplastic",
    "trasformation": "transformation",
    "verrocous": "verrucous",
    "langherans": "langerhans",
    "fibromixoma": "fibromyxoma",
    "pseudomixoma": "pseudomyxoma",
}

# British -> US spelling (word starts), as used by MONDO and NCIT labels.
US_SPELLING: dict[str, str] = {
    "oesophag": "esophag",
    "leukaem": "leukem",
    "tumour": "tumor",
}

# Abbreviations that should be expanded. Match whole words only.
# "GCT" is not here on purpose: it can mean granulosa cell tumour or germ
# cell tumour.
ABBREVIATIONS: dict[str, str] = {
    "scc": "squamous cell carcinoma",
    "gist": "gastrointestinal stromal tumor",
    "mpnst": "malignant peripheral nerve sheath tumor",
    "ibt": "intrahepatic bile tract",
    "ebt": "extrahepatic biliary tract",
}

# Phrases that are frequent in rare-cancer lists but rarely appear in ontology
# labels. Keep this list small and documented: every entry is a curation decision.
PHRASE_REPLACEMENTS: dict[str, str] = {
    "nasal cavity and sinuses": "nasal cavity and paranasal sinuses",
}

NORMALIZED = "normalized_label"
SEARCH = "search_label"


@dataclass
class LabelResult:
    normalized: str
    search: str
    changes: list[tuple[str, str, str, str]] = field(default_factory=list)  # field, original, fixed, rule
    flags: list[str] = field(default_factory=list)


def _match_case(source: str, replacement: str) -> str:
    """Write ``replacement`` in the case of ``source`` (UPPER, Title or lower)."""
    if source.isupper():
        return replacement.upper()
    if source[:1].isupper():
        return replacement[:1].upper() + replacement[1:]
    return replacement


class _Steps:
    def __init__(self, text: str, fld: str, changes: list):
        self.text, self.fld, self.changes = text, fld, changes

    def apply(self, rule: str, pattern: str, repl, flags: int = re.I) -> None:
        fixed = re.sub(pattern, repl, self.text, flags=flags)
        if fixed != self.text:
            self.changes.append((self.fld, self.text, fixed, rule))
            self.text = fixed


def clean_label(label: str) -> LabelResult:
    """Return the normalized and search labels, the logged changes and flags.

    >>> r = clean_label("Adenocarcinoma with variants of oesophagus")
    >>> r.normalized
    'adenocarcinoma of esophagus'
    >>> clean_label("Adenocarcinoma NOS").search
    'adenocarcinoma'
    """
    changes: list = []
    flags: list[str] = []
    s = _Steps(label.strip(), NORMALIZED, changes)

    nfkc = unicodedata.normalize("NFKC", s.text)
    if nfkc != s.text:
        changes.append((NORMALIZED, s.text, nfkc, "nfkc"))
        s.text = nfkc

    typos = "|".join(map(re.escape, TYPOS))
    s.apply("typo", rf"\b({typos})\b", lambda m: _match_case(m.group(0), TYPOS[m.group(0).lower()]))

    for old, new in US_SPELLING.items():
        s.apply("us_spelling", rf"\b{old}", lambda m, new=new: _match_case(m.group(0), new))

    # "... intrahepatic bile tract (IBT)": the bracket only defines the
    # abbreviation, so it goes before expanding.
    for abbr, full in ABBREVIATIONS.items():
        if re.search(rf"\b{re.escape(full)}\b", s.text, re.I):
            s.apply("abbreviation_definition_removed", rf"\s*\({abbr}\)", "")
    for abbr, full in ABBREVIATIONS.items():
        s.apply("abbreviation", rf"\b{abbr}\b", full)

    s.apply("with_variants_removed", r"\s*\bwith variants\b", "")
    for old, new in PHRASE_REPLACEMENTS.items():
        s.apply("phrase", rf"\b{re.escape(old)}\b", new)

    s.apply("nos_comma", r"(?<!,)\s+NOS\b", ", NOS", flags=0)

    if s.text.count("(") != s.text.count(")"):
        flags.append("unbalanced brackets in label")

    normalized = re.sub(r"\s+", " ", s.text.lower()).strip(" ,;")

    q = _Steps(normalized, SEARCH, changes)
    q.apply("nos_stripped", r"\s*,\s*nos\b", "")
    before = q.text
    q.apply("not_net_removed", r"\s*≠\s*net\b", "")
    if q.text != before:
        flags.append("label says '≠ NET' (not neuroendocrine); removed for search")

    return LabelResult(normalized, q.text.strip(" ,;"), changes, flags)


def normalize_label(label: str) -> str:
    """Return a cleaned, lower-case version of ``label``.

    >>> normalize_label("  Squamous cell carcinoma WITH VARIANTS of nasal cavity and sinuses ")
    'squamous cell carcinoma of nasal cavity and paranasal sinuses'
    >>> normalize_label("Adult GCT")
    'adult gct'
    """
    return clean_label(label).normalized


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
