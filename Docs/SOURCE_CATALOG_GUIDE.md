# SIE Research Source Catalogue — v1.0.0

## Purpose

`source_catalog.json` is a curated directory of places where a researcher can investigate a topic. It is used to recommend **where to search**, not to claim that SIE has searched a platform or retrieved a particular paper.

The first release covers multidisciplinary scholarly discovery, engineering and computing, biomedical research, law, economics and business, patents, government data, and selected natural-science repositories. It includes India-specific legal, patent, and public-data resources alongside international sources.

## File placement

Place `source_catalog.json` in the project root:

```text
semantic-intelligence-engine/
├── source_catalog.json
├── api.py
├── search_service.py
└── ...
```

No existing Python file needs to be replaced at this stage. The catalogue is a data file; the recommender will read it in a later implementation step.

## Record structure

Each entry under `sources` contains:

| Field | Purpose |
|---|---|
| `source_id` | Stable machine-readable identifier. Use this for references in output and tests. |
| `name` | Human-readable source name. |
| `url` | Curated official homepage or search portal. Do not let the LLM generate this field. |
| `category` | Broad kind of platform, such as patent database or scholarly search. |
| `operator_type` | Type of organization operating the platform. |
| `access_model` | General access expectation; not a guarantee that every document is free. |
| `geographic_scope` | Geographic or jurisdictional coverage. |
| `domains` | Broad research domains for matching. |
| `subdomains` | More specific topics for matching. |
| `resource_types` | Kinds of material discoverable there. |
| `recommended_when` | Explanation of when the platform is useful. |
| `limitations` | Important caveat to show users. |
| `query_guidance` | Advice for constructing a useful search on that platform. |

## Matching principles for the future recommender

1. Match on both domain and subdomain; do not recommend a platform solely because one keyword overlaps.
2. Keep the source's geographic scope in the match. For example, India Code is an Indian legislation source, not a global law database.
3. Distinguish scholarly discovery platforms, official primary sources, repositories, patent databases, and data portals. They are not interchangeable.
4. Do not label a source or paper as peer-reviewed merely because it appears in a search result or repository.
5. Preserve and display the `limitations` and `access_model` fields with recommendations.
6. Return the curated `url` unchanged. The language model may explain a recommendation but must not invent or rewrite its URL.
7. A recommendation means "this is a suitable place to investigate". It does not mean the platform was searched or that relevant results exist.
8. The catalogue is a starter set. Add new entries only after checking the operator, coverage, purpose, and official URL.

## Access model meanings

- `open_access_repository`: The repository is designed to provide open access to deposited material. Individual licences and records still need checking.
- `free_search_full_text_varies`: Searching is generally free, but access to full documents varies.
- `free_metadata_full_text_varies`: Metadata is freely searchable; full text may be elsewhere or unavailable.
- `subscription_or_mixed`: Some material or services require institutional or individual access.
- `official_public_database`: An official public portal for records such as legislation, patents, or clinical-trial registrations.
- `official_public_repository`: A government or intergovernmental repository with publicly available institutional outputs; content scope is limited to that institution's remit.

## Important boundaries

- Google Scholar, OpenAlex, Semantic Scholar, CORE, and Crossref are discovery or metadata services. They are not equivalent to the original publisher or official record.
- arXiv and SSRN contain preprints or working papers; do not imply peer review without checking the publication record.
- ClinicalTrials.gov records are submitted by sponsors or investigators; listing alone is not a government approval of a study.
- Google Patents is useful for preliminary discovery. Confirm legal status through the relevant patent office.
- For legal research, prioritize the official law or court portal for the relevant jurisdiction. Aggregators can support discovery but should not replace checking primary legal materials.

## Validation

The JSON file should parse as UTF-8 JSON. `source_id` values must be unique, every `url` must use HTTPS, and all enum-like values should remain consistent with `controlled_values`.
