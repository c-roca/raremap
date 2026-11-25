# raremap

Annotate any table of rare diseases with codes from public ontologies and
terminologies (MONDO, Orphanet, NCIT, ICD-10, ICD-11, OMIM, UMLS), with a
confidence level and provenance for every mapping.

The first use case is the [RARECAREnet](https://www.esmo.org/policy/rare-cancers-working-group/what-are-rare-cancers/families-and-list-of-rare-cancers)
list of rare cancers, but the tool works on any CSV, TSV or Excel file that has
a column of disease names.

> **Status: early development (v0.1.0).** Reading tables, normalising labels,
> the output data model and validation work. Ontology lookups are in progress
> (see the roadmap).

## How it works

```
input table ──► normalise labels ──► search sources ──► expand cross-references
                                       (OLS: MONDO,        (OMIM, UMLS, ICD-10,
                                        NCIT, Orphanet)      ICD-11 via MONDO/Orphanet)
                                                │
                                                ▼
             annotated table ◄── validate ◄── choose best candidate
             + SSSOM mappings    (LinkML)     (rules, optional LLM step that can
             + review report                   only pick among real candidates)
```

Design principles:

- **Never invent identifiers.** Every code comes from a source API; the optional
  LLM step only chooses among retrieved candidates.
- **Provenance for every mapping.** Each row records how it was matched and
  whether a person should review it.
- **Validation by schema.** The output follows a [LinkML](https://linkml.io)
  data model (`schema/raremap.yaml`) with format rules for every code type.
- **Sources must agree.** When MONDO and Orphanet disagree (for example on an
  ICD-10 code), the row is flagged for review.

## Install

```bash
git clone https://github.com/c-roca/raremap.git
cd raremap
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
```

## Usage

```bash
raremap annotate data/examples/example_input.csv \
  --column entity \
  --topography-column icdo3_topography \
  --tier-column tier --family-column family \
  --out results/

raremap validate results/annotations.yaml
```

Output in `results/`:

| File | Content |
|---|---|
| `annotations.yaml` | One annotation per row, valid against the LinkML schema |
| `annotated.tsv` | The original table with `raremap_*` columns added |

## Data model

The model lives in [`schema/raremap.yaml`](schema/raremap.yaml). Key fields:

| Field | Example | Rule |
|---|---|---|
| `mondo_id` | `MONDO:0001234` | `MONDO:` + 7 digits |
| `orphanet_id` | `ORPHA:654` | `ORPHA:` + digits |
| `omim_ids` | `OMIM:162300` | 6 digits, multivalued |
| `umls_cuis` | `UMLS:C0027819` | `C` + 7 digits, multivalued |
| `icdo3_topography` | `C56` | ICD-O-3 topography |
| `confidence` | `high` / `medium` / `low` / `none` | enum |
| `match_method` | `exact_label`, `exact_synonym`, `fuzzy`, `llm_choice`, `manual`, `no_match` | enum, aligned with SSSOM justifications |

Generate other formats from the schema:

```bash
gen-json-schema schema/raremap.yaml > docs/raremap.schema.json
gen-doc schema/raremap.yaml -d docs/schema
```

## Sources and licences

raremap stores identifiers, not the content of the sources. Check each source's
terms before redistributing results.

| Source | Use | Licence / access |
|---|---|---|
| MONDO | disease terms, cross-references | CC BY 4.0 |
| Orphanet (ORPHAcodes) | rare disease terms, ICD/OMIM/UMLS alignments | CC BY 4.0 |
| NCIT | cancer terms | public domain (NCI) |
| OLS4 (EMBL-EBI) | search API | free |
| OMIM | identifiers only | content is copyrighted; API needs a key |
| UMLS | CUIs only | needs a free UTS licence |
| ICD-10 / ICD-11 / ICD-O-3 | codes | WHO; codes only, not the classifications |

## Roadmap

- [x] Read CSV/TSV/Excel, normalise labels, carry over RARECAREnet columns
- [x] LinkML output model with validation, tests and CI
- [ ] Extract the RARECAREnet list into a clean input table
- [ ] Search OLS (MONDO, NCIT, Orphanet) with caching
- [ ] Expand cross-references (OMIM, UMLS, ICD-10, ICD-11)
- [ ] Choose the best candidate, set confidence, check agreement between sources
- [ ] Optional LLM disambiguation step
- [ ] Export SSSOM mappings
- [ ] Evaluate against a manually reviewed sample and report accuracy

## Author

Carla Roca — bioinformatician (PhD in Biomedicine, cancer genomics).
