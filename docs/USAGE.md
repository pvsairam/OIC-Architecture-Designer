# Usage

The skill is conversational. Describe an integration in your own words. The skill writes a structured requirements file, asks what is missing, then generates the architecture. The [examples](examples/README.md) show complete runs with their inputs and outputs.

## 1. Design from a business requirement

Prompt:

> Every night we receive an order CSV (about 3 MB) on a partner SFTP server. Create each order in our order-management REST API. If one row fails, keep going and email the support team. Orders must not be created twice.

What happens:

1. The skill writes `requirements.json`.
2. `oic_design.py check` lists what is still open. Blocking questions come first, and the skill asks them before it designs.
3. `oic_pipeline.py requirements requirements.json -o oic-out/` writes the diagram, guide, test scenarios, review and consistency report.
4. The skill summarises the chosen pattern, what is proposed and what is verified, the open items and what the review did not check.

Commands:

```bash
python3 oic-architecture-designer/scripts/oic_design.py check requirements.json
python3 oic-architecture-designer/scripts/oic_pipeline.py requirements requirements.json -o oic-out/
```

```powershell
python oic-architecture-designer\scripts\oic_design.py check requirements.json
python oic-architecture-designer\scripts\oic_pipeline.py requirements requirements.json -o oic-out\
```

## 2. Check a mapping

Give the skill a sample or schema for each side. Build a field catalog for each file with `field_catalog.py`, write a mapping specification (`schemas/mapping.schema.json`) and run `check_mapping.py`. Pass the specification to the pipeline with `--mapping`. Without metadata the guide marks mappings `UNVERIFIED`. [Example 01](examples/01-supplier-creation-rest/README.md) shows this.

## 3. Document an existing integration (secondary mode)

```bash
python3 oic-architecture-designer/scripts/oic_pipeline.py iar MyIntegration.iar -o oic-out/ --anonymize
```

`--anonymize` replaces names with pseudonyms. Unsupported constructs are listed, and the run ends with exit code 4 and review status `incomplete`. Action names from the archive are kept exactly as they are in the archive.

## 4. Ask a documentation question

```bash
python3 oic-architecture-designer/scripts/kb_query.py --tag stageFile
python3 oic-architecture-designer/scripts/kb_query.py --id adapter.ftp.size
python3 oic-architecture-designer/scripts/kb_query.py --gaps
```

Answers cite the Oracle page, the date it was read and how it was read.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Done |
| 1 | Error |
| 2 | Schema validation failed |
| 3 | Blocked by questions, or no documented pattern matched |
| 4 | Done, but archive extraction was incomplete |
| 5 | Done, but `consistency.json` lists contradictions between the artifacts |

## The consistency report

`consistency.json` is produced on every requirements run. It compares the requirements, workflow model, guide, test scenarios and review, and lists contradictions. Examples: a requirement for routing with no Switch, a guide that leaves out a node, a connection whose documented security options the review says are not covered, or a requirement (notification, duplicate prevention, recovery, retry) that the diagram does not contain and the guide does not report. An empty list means none were found by these checks. It does not mean the design is correct. If the list is not empty the pipeline exits with code 5 and prints each problem.

## Incomplete implementation items

When the requirements ask for something the diagram does not draw, the skill lists it in the guide under open items as "Incomplete implementation item". Typical cases are a failure notification, duplicate prevention, a recovery path and retry logic. The diagram is a proposal that is not complete until you have dealt with each item.

## What a good answer from the assistant looks like

It names the pattern, separates proposed from documented elements, cites knowledge-base ids for Oracle facts, says "not verified" where it cannot support a statement, lists incomplete implementation items, and does not say the design is free of defects.
