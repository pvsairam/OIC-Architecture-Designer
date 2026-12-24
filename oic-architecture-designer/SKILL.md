---
name: oic-architecture-designer
description: Designs Oracle Integration (OIC Gen3) architectures from plain-language business requirements. Asks clarifying questions, picks documented adapters and patterns, renders an architecture diagram (HTML/SVG/PNG), and writes an implementation guide with test scenarios and a cited architecture review. Also visualises and documents an existing .iar archive. Use when asked to design, diagram, document or review an Oracle Integration Cloud integration.
license: MIT
compatibility: Python 3.10+ with the standard library only; works offline. Network access is needed only to add new Oracle documentation facts to the knowledge base.
metadata:
  version: "0.1.1-beta"
  product: "Oracle Integration 3"
---

# OIC Architecture Designer

Turn business requirements (or an existing `.iar`) into: a validated workflow model, a diagram in the approved visual style, an implementation guide, functional test scenarios and a cited review.

**Where things are.** `<SKILL_DIR>` is the folder that contains this `SKILL.md` (Claude Code substitutes `${CLAUDE_SKILL_DIR}`; on other platforms use the folder's actual path). Run tools as `python <SKILL_DIR>/scripts/<tool>.py` (use `python3` if `python` is not Python 3.10+). **Write all outputs to a working folder outside `<SKILL_DIR>`** (for example `./oic-out/`), never into the skill folder. On first use, or if anything fails, run `python <SKILL_DIR>/scripts/selftest.py --no-network` (offline installation check). Tools are written for `python -I`-style isolation and need no packages.

## Non-negotiable rules
1. **Never fabricate Oracle facts, and never treat a search summary as evidence.** Adapter capabilities, limits, action behaviour, security policies and versions come only from `references/kb/` (query with `kb_query.py`). If a fact is not there, say "not verified" and tell the user where to check; do not answer from memory. The KB lists its known gaps (`kb_query.py --gaps`), treat them as unknown.
2. **Never invent names or metadata.** Endpoint names, fields, schemas and fault names come from the user, an archive or supplied metadata. Unknown = ask, or write TBD.
3. **Never claim a design is correct or "defect-free".** Reports say what was and was not checked. Repeat the review's disclaimer when presenting results.
4. **Schema validation is mandatory.** Every tool validates its input/output against `schemas/*.json` and fails closed. Do not bypass it or hand-edit a model so it "passes".
5. **Flag unsupported constructs and incomplete extraction explicitly** (`kind: "unknown"`, review status `incomplete`, exit code 4). Never present a partial extraction as complete.
6. **Protect secrets and client data.** Never print connection properties, wallet data or credentials. Never put `.iar` files or client identifiers in public output; use `anonymize_model.py` and `check_public_release.py` before sharing anything.
7. Design-only statements are labelled `design-heuristic`; only KB-backed statements are `oracle-documented`.
8. **Be honest about data handling.** The scripts run offline, but this conversation may be processed by a cloud AI service. Tell users not to paste credentials or production data, and to use placeholders and synthetic samples.
9. **Report required-but-missing items.** If the requirements ask for a notification, duplicate prevention, recovery or retry that the diagram does not contain, say so as an "Incomplete implementation item" (the guide lists them). Never present such a diagram as complete.

## Mode A: requirements to architecture (primary)
1. **Capture.** From the user's text, fill `requirements.json` (`schemas/requirements.schema.json`; see `references/requirements-guide.md`). Leave unknown fields out or `"unknown"`, never guess.
2. **Check completeness:** `python scripts/oic_design.py check requirements.json`. Ask the user the `blocking` questions first, then `important` ones (batch them, explain *why* using each question's `why`). Update `requirements.json` with the answers and re-run until there are no blocking questions. Record remaining gaps in `assumptions` / `openQuestions`.
3. **Metadata for mappings.** Ask for a schema or sample for every endpoint (XSD/WSDL/OpenAPI, sample JSON/XML, CSV header). Build catalogs: `python scripts/field_catalog.py FILE > catalog.json`; write a mapping spec (`schemas/mapping.schema.json`) and verify it: `python scripts/check_mapping.py spec.json`. Without metadata, mappings stay UNVERIFIED, say so.
4. **Generate everything:** `python scripts/oic_pipeline.py requirements requirements.json -o out/ [--mapping spec.json]` →
   `workflow.json`, `diagram.html`, `guide.md`, `review.json`, `test-scenarios.json`, `questions.json`, `design-report.json`.
   Exit 3 = blocked (read `questions.json`) or no documented pattern matched (read `design-report.json`; design manually or ask).
   Exit 5 = the generated artifacts contradict each other: read `consistency.json`, tell the user each problem, and do not present the design as consistent. An empty `consistency.json` means no contradiction was found by these checks, not that the design is right.
5. **Present** (see "Presenting results").

Fusion integrations: every ERP/HCM/SCM endpoint needs a stated **mechanism** (REST/SOAP, FBDI, HDL, ESS, BI Publisher, business event, Atom feed, HCM extract); SCM is served by the ERP Cloud adapter per the documentation read. Documented limits (5-minute synchronous flows, 6-hour scheduled runs, 5 parallel branches, 1 GB FTP reads, 10/100 MB stage-file reads, private-endpoint and agent restrictions) are enforced as questions or review errors. See `references/capability-matrix.md` (documentation-verified versus archive-verified) and `references/limitations.md` (what is and is not supported) before promising anything.

### Refining the generated design
The pipeline output is a **starting proposal**. You may refine `workflow.json` when the requirement calls for more than the pattern provides (keep the original as `workflow.template.json`). Every edit must still pass schema validation: afterwards re-run `oic_review.py workflow.json --requirements requirements.json`, `oic_guide.py workflow.json --requirements requirements.json -o guide.md --diagram diagram.html` and `build_html.py workflow.json diagram.html`. Keep edited nodes `status: "proposed"` (or `"unverified"`), keep `needs` honest, and tell the user each deviation from the template, why, and its evidence (a KB id, or "design-heuristic").

## Mode B: existing `.iar` (secondary)
`python scripts/oic_pipeline.py iar file.iar -o out/ [--anonymize]` (or `extract_iar.py` alone). Reading is in-memory and hardened; connection properties are never read. Exit 4 / review `incomplete` means unsupported constructs were found: list them for the user and offer to add them to `references/element-registry.json` after verification against a real archive (never guess an element's meaning). Only single-integration archives are supported.

## Answering Oracle documentation questions
`python scripts/kb_query.py --tag stageFile` · `--id adapter.ftp.size --oic-version 26.01` · `--text "private endpoint"` · `--gaps`. Results include source URL, retrieval date, verification level and version applicability. To add knowledge, follow `references/kb-maintenance.md` (fetch the official page, paraphrase, cite, set the verification level honestly).

## Presenting results
- Open with status: requirement status, review status, count of open items; then the diagram (`diagram.html`; SVG/PNG export buttons in its toolbar) and the guide.
- State what is **proposed/unverified** and what the user must still supply. Quote the review's *not checked* list.
- Cite KB ids / Oracle pages for every documented claim; keep heuristics labelled.
- IAR vs. design discrepancies: the diagram follows the archive. A known difference with an original designer screenshot is recorded in `references/known-discrepancies.md`.

## Tool index
| Tool | Purpose |
|---|---|
| `oic_design.py check|design` | completeness questions; requirements → model |
| `oic_pipeline.py requirements|iar` | end-to-end run |
| `oic_review.py` | checks + recommendations for any model |
| `oic_guide.py` | guide + scenarios from a model |
| `extract_iar.py` | archive → model (`--strict`, `--html`) |
| `build_html.py` | model → offline HTML/SVG diagram |
| `field_catalog.py`, `check_mapping.py` | mapping metadata and verification |
| `kb_query.py` | knowledge base lookup |
| `capability_matrix.py` | documentation- vs archive-verified coverage |
| `selftest.py` | offline installation self-test |
| `anonymize_model.py`, `make_denylist.py`, `check_public_release.py` | public-release safety (repository maintainers) |

Exit codes: 0 ok · 1 error · 2 schema validation failed · 3 blocked/no pattern · 4 done but extraction incomplete.

## Visual design
The renderer implements the approved design system (`references/design-contract.md`, tokens in `schemas/design-tokens.json`): ivory squircle tiles, dotted animated connectors, nested translucent containers, amber fault lanes, bundled Inter font, zoom/pan/fit, SVG and PNG export. Do not restyle it; change topology only via the workflow model.

## References
`references/design-contract.md` · `references/requirements-guide.md` · `references/kb-maintenance.md` · `references/patterns.json` · `references/adapter-selection.json` · `references/element-registry.json` · `references/kb/*.json` · `references/limitations.md` · `references/capability-matrix.md` · `references/known-discrepancies.md` · `schemas/`.
