# Verified capabilities, limitations and unsupported patterns (v0.1.0-beta)

Read this before promising a result. Evidence levels: **documentation-verified** (read on 2026-12-24 from primary Oracle documentation; ids refer to `references/kb/`), **archive-verified** (seen in real `.iar` files), **unverified**. Nothing here was run in an Oracle Integration instance.

## What the skill does, and how far it can be trusted
| Capability | Level | Notes |
|---|---|---|
| Completeness analysis of requirements, with ranked questions | tested | Rules are deterministic; they only know the checks listed in `scripts/oic_iar/requirements.py` |
| Architecture proposal from 18 patterns | design | 2 patterns follow a documented sequence (`erp-ess-job-chain`, `erp-bip-export-submit`); 15 are design heuristics assembled from documented blocks; 1 is modelled on an archived Oracle sample |
| Adapter selection | documentation | REST, SOAP, FTP/SFTP, ERP Cloud (also SCM), HCM Cloud; database only partly (Oracle AI Database adapter) |
| Documented limits enforced as questions/review errors | documentation | 5-minute synchronous flows, 6-hour scheduled runs, 5 parallel branches (not in loops), 1 GB FTP reads, Stage File 10 MB guidance / 100 MB limit, private-endpoint and connectivity-agent restrictions, FBDI/ERP event restrictions |
| Source-to-target mapping **verification** | tested | Field existence, type, cardinality against supplied XSD/sample JSON/sample XML/CSV header. It does not generate mappings or XSLT |
| Implementation guide, test scenarios, review | tested | Every documented claim cites a knowledge-base entry; expected results are labelled documented / model-derived / inferred / to-confirm |
| Diagram (HTML+SVG, SVG, PNG) | tested | Approved visual design; offline; Inter font bundled |
| IAR extraction (secondary mode) | archive | receive, reply, invoke, transformer, stage file, for-each, try/catch (fault name resolved), logger. Everything else is reported as `unknown` — never guessed |

## Not supported
- **Generating or importing integrations**: no `.iar`/`.par` is written, nothing is deployed or activated, no connection is created.
- **Executing against Oracle Integration or Fusion**: there is no live validation; designs are proposals.
- **Archives**: only single-integration `.iar` files (no `.par`); constructs whose XML was never observed (switch, while, parallel, assign, wait, notification, throw/re-throw fault, stop, callback, child-integration call, data stitch, global fault handler) are drawn as `unknown` when extracted.
- **Several flows per request**: callback, child, dispatcher and delivery flows are described as open items, not generated. Only the first source and first target are modelled unless routing/fan-out is requested (a warning says so).
- **Adapters and areas outside the knowledge base**: Kafka, JMS/MQ, MLLP, B2B/AS2, healthcare, RPA, Process Automation, Decisions, OCI services/AI actions, File Server, human-in-the-loop, event publish/subscribe queues, Salesforce/Workday/SAP and other SaaS adapters, MySQL/PostgreSQL/Database Cloud Service capabilities. They are reported as *unverified* if requested.
- **Patterns not available**: multi-source joins/aggregation, long-running human approvals, orchestration with several triggers, EDI, streaming, request/reply over asynchronous messaging, parallel processing inside loops (not allowed by Oracle), bulk loading with HDL beyond the invocation step.
- **Unverified specifics** (declared as knowledge-base gaps): HDL and FBDI file layouts and size limits, ESS job parameters, BI Publisher limits, default Fusion REST page size, scope-handler precedence and behaviour after a re-throwing handler, how credentials are stored, built-in duplicate prevention, the mapper function reference, Oracle Integration release 27A.
- **Documentation drift**: Oracle documentation changes continuously. Entries show their retrieval date; re-check before relying on a limit.

## Behaviour to expect
- If a fact is not in the knowledge base the skill says "not verified" instead of answering from memory.
- Natural language is turned into `requirements.json` by the AI model running the skill, not by a parser. Always read the questions and assumptions it reports.
- A review status of `no-findings` never means the design is correct; `incomplete` means unsupported constructs were present.

## Platform notes (documented, not all tested)
- **Claude.ai / Desktop**: requires code execution ("Create and edit files") to run the scripts; zip size limits for skills are not published. Not testable here.
- **Claude Code**: tested (see the validation report).
- **Codex**: skill discovery locations and format taken from OpenAI documentation; Codex was not available for testing.
- **ChatGPT**: Skills upload exists for eligible Business, Enterprise, Healthcare and Edu workspaces; its zip format, size limits and script execution are not documented. Not tested.
