"""Look up candidate terms in the EBI Ontology Lookup Service (OLS4).

TODO (task 3 in CLAUDE.md): implement and test against the live API.

Useful endpoints (check the current docs at https://www.ebi.ac.uk/ols4/help):
- Search:  GET https://www.ebi.ac.uk/ols4/api/search?q=<label>&ontology=mondo,ncit,ordo&rows=10
- Term:    GET https://www.ebi.ac.uk/ols4/api/ontologies/<ontology>/terms/<double-encoded IRI>
  MONDO terms carry cross-references (database_cross_reference) to OMIM,
  Orphanet, UMLS, ICD-10, NCIT... which is how we fill the other columns.

Rules:
- Never invent identifiers: only return what the API returned.
- Record which ontology version answered (for provenance).
- Cache responses on disk so re-runs are fast and reproducible.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Candidate:
    """One term returned by a source for a given label."""

    curie: str                 # e.g. "MONDO:0001234"
    label: str                 # preferred label in the ontology
    synonyms: list[str] = field(default_factory=list)
    xrefs: list[str] = field(default_factory=list)  # e.g. ["OMIM:123456", "Orphanet:654"]
    source: str = "ols"
    score: float = 0.0


def search(label: str, ontologies: tuple[str, ...] = ("mondo", "ncit", "ordo"), rows: int = 10) -> list[Candidate]:
    """Return candidate terms for ``label``. Not implemented yet."""
    raise NotImplementedError("Task 3: implement the OLS search (see module docstring).")
