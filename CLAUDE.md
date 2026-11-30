# raremap — working notes for Claude Code

## What this project is
A command-line tool that annotates any table of rare diseases with codes from
public ontologies and terminologies (MONDO, Orphanet, NCIT, ICD-10, ICD-11,
OMIM, UMLS). First use case: the RARECAREnet list of rare cancers.

The owner (Carla) is building this to learn LinkML, ontology mapping and
agent-assisted curation. **Work in small steps, explain each change, and let
her review before moving on.** Prefer clear, simple code over clever code.

## Ground rules
- Never invent identifiers. Every code must come from a source response.
- Every mapping records `match_method`, `confidence` and, when needed,
  `needs_review` + `review_reason`.
- The output must always validate: `raremap validate results/annotations.yaml`.
- Run `pytest -q` and `linkml-lint schema/raremap.yaml` before every commit.
- Add or update a test for each new function. Mock network calls in tests.
- Cache API responses under `.cache/` (git-ignored) so runs are reproducible.
- Never commit API keys (`.env` is git-ignored), patient data or copyrighted
  text. Store identifiers only.
- Small commits with clear messages.

## Layout
- `schema/raremap.yaml` — LinkML data model of the output
- `src/raremap/normalize.py` — label cleaning and code splitting (done)
- `src/raremap/io.py` — read tables, write YAML/TSV (done)
- `src/raremap/icdo3.py` — ICD-O-3 cells → `Icdo3Criterion` objects, with change log (done)
- `src/raremap/annotate.py` — builds annotations; lookups to be added
- `src/raremap/sources/` — one module per source (OLS, Orphanet, ...)
- `src/raremap/cli.py` — `raremap annotate` and `raremap validate`
- `data/examples/` — small example input and output
- `data/raw/` — downloaded source files (git-ignored)

## Tasks (in order)

1. **RARECAREnet input table.**
   Source: the RARECAREnet Excel list (Dec 2015),
   `data/raw/rarecarenet_list_dec15.xlsx` (git-ignored), read with openpyxl
   (not a PDF). Cite Gatta et al., Lancet Oncol 2017;18(8):1022-1039.
   `scripts/extract_rarecarenet.py` produces
   `data/rarecarenet/rarecarenet_list.csv` with columns
   `source_row, tier, family, entity, has_footnote, is_rare,
   icdo3_topography, icdo3_morphology, icdo3_morphology_note`.
   Keep identifiers and names only (no incidence figures, no source notes:
   notes become short categories). Blank source cells stay blank; tier-3
   `is_rare` comes from the tier-2 parent. Reuse terms are unclear, so the
   CSV is git-ignored: only the script and its tests are committed.

2. **Normalisation from real data.** ✅ Done. Look at the real labels and extend
   `PHRASE_REPLACEMENTS` / `ABBREVIATIONS` only where it helps matching.
   Document every rule with a test.

3. **OLS search** (`sources/ols.py`). Implement `search()` against OLS4 for
   MONDO, NCIT and Orphanet (ORDO). Return `Candidate` objects with label,
   synonyms and score. Add caching and polite rate limiting.
   Notes from Task 2: search with `search_label` (not `normalized_label`).
   Tier-3 labels need site context from the family / ICD-O-3 topography.
   Slash alternatives ("leukaemia/lymphoma") and inverted "noun, modifier"
   forms ("Seminoma, anaplastic") become extra query variants.

4. **Cross-references.** For the chosen MONDO / Orphanet term, collect
   OMIM, UMLS, ICD-10, ICD-11 and NCIT cross-references. Consider
   `sources/orphanet.py` for Orphanet's own alignments.

5. **Decision rules.** Pick the best candidate: exact label > exact synonym >
   fuzzy. Set `confidence`. Flag rows where sources disagree or where the
   best score is low.

6. **Optional LLM step** (`pip install -e ".[llm]"`, key in `ANTHROPIC_API_KEY`).
   Only for ambiguous rows. The model receives the label and the retrieved
   candidates and must answer in JSON with one of the candidate CURIEs (or
   "none") plus a short rationale. Reject any answer that is not in the
   candidate list. Log prompts and answers for review.

7. **SSSOM export.** Write `results/mappings.sssom.tsv` with subject (input
   row), predicate (`skos:exactMatch` / `skos:closeMatch`), object, and
   mapping justification.

8. **Evaluation.** Carla reviews a sample of 30–40 rows from her own field
   (ovarian, thyroid, nervous-system tumours) and marks the correct code.
   Write `scripts/evaluate.py` to report accuracy by method and confidence,
   with and without the LLM step, and list the error types.

9. **Report.** `results/report.md`: rows mapped, flagged, by confidence, by
   source agreement, and the evaluation results.
