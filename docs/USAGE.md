# Usage examples

The skill is conversational: describe an integration in your own words. It extracts a structured requirements file, asks what is missing, and then generates the architecture. Everything below was produced by the tools in this release; see `docs/example-output/` for complete results.

## 1. From a business requirement
Prompt: *"Every night we receive an order CSV (about 3 MB) on a partner SFTP server. Create each order in our order management REST API. If one row fails, keep going and email the support team. Orders must not be created twice."*

Expected behaviour
1. It writes `requirements.json` (trigger schedule, SFTP source, REST target, per-record processing, duplicate prevention required, skip-and-continue).
2. `oic_design.py check` reports what is still open (for example: authentication of each endpoint, schema/sample of both sides, expected record count, network reachability) — **it asks you** before designing when anything is *blocking*.
3. `oic_pipeline.py requirements requirements.json -o oic-out/` produces `workflow.json`, `diagram.html` (zoom/pan/fit, SVG and PNG export), `guide.md`, `review.json`, `test-scenarios.json`.
4. It summarises: chosen pattern and why, what is proposed vs verified, open items, review findings and what was *not* checked.

## 2. Verify a mapping
Give it a sample or schema for each side. `field_catalog.py customer.csv > src.json`, `field_catalog.py target.json > tgt.json`, write a mapping spec (`schemas/mapping.schema.json`), then `check_mapping.py spec.json`. Without metadata the guide says *UNVERIFIED*.

## 3. Document an existing integration (secondary mode)
`oic_pipeline.py iar MyIntegration.iar -o oic-out/ --anonymize` (the `--anonymize` flag pseudonymises names before the files leave your machine). Unsupported constructs are listed and the run ends with exit code 4 / review status `incomplete`.

## 4. Ask a documentation question
`kb_query.py --tag stageFile`, `kb_query.py --id adapter.ftp.size`, `kb_query.py --gaps`. Answers cite the Oracle page and say how it was read.

## Typical exit codes
0 done · 1 error · 2 schema validation failed · 3 blocked by questions or no matching pattern · 4 done but extraction incomplete.

## What a good answer from the AI looks like
It names the pattern, lists proposed vs documented elements, cites knowledge-base ids for Oracle facts, says "not verified" for gaps, and never states that the design is defect-free.
