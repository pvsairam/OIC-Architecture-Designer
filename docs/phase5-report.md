# Phase 5 report — knowledge expansion and architecture validation

## 1. Evidence rules applied
- Only pages actually fetched from docs.oracle.com (and, for FSCR and the sample repository, Oracle's GitHub organisation) are evidence. Search-engine summaries were **not** accepted: the two earlier knowledge-base entries that rested on them were removed, and the schema no longer allows that verification level.
- Each entry records how the page was read (`fetched` = the reader returned the page's own text, `fetched-summary` = the reader summarised it), the retrieval date and the guide release shown (Using Integrations G36915-62 Dec 2026; Provisioning G13369-88 Dec 2026; ERP adapter F45581-53; HCM F45583-22; SOAP F45611-28; Oracle AI Database F45575-19; FTP F45554-32; REST F45599-69).
- 127 entries in 7 topic files (actions, limits, security, adapters, fusion, operations, transformation) plus 20 explicit **gaps**.

## 2. What was verified, by requested topic
| # | Topic | Result |
|---|---|---|
| 1 | Service limits | **Read in full** (component pages): flow durations, loops, parallel, stage file, concurrency/message packs, async queue depth, adapter payloads, agent, retention, recovery, project limits, API limits |
| 2 | Scope / global fault handler | Read: default and named handlers, catch-all wording, outcomes, re-throw, throw new fault, global handler content and runtime behaviour. **Not stated:** handler precedence, behaviour after a re-throwing handler, fault propagation from loops/children |
| 3 | Connection security | Read: REST/SOAP/FTP/ERP/HCM policies, OAuth flows, certificates, roles, allowlist. **Not found:** how credentials are stored at rest |
| 4 | Agent and private endpoints | Read: agent components, requirements, groups/HA, adapters list, updates; private endpoint prerequisites, limits, adapter list, restrictions |
| 5 | Adapters | REST, SOAP, FTP/SFTP, ERP, HCM read; Oracle AI Database read; MySQL/PostgreSQL/DBaaS guides only located |
| 6 | FBDI / HDL / ESS / BIP | ERP-adapter pages read (FBDI invoke and callback, 4-step ESS chain, ExportBulkData, deprecated SubmitJobwithOutput) and Fusion REST importBulkData/ExportBulkData. **Not found:** FBDI/HDL guides (script-rendered indexes, HTTP 403 redirectors), HDL flow and limits, ESS parameters, BIP size limits |
| 7 | Scheduled / sync / async | Read: schedule behaviour, parameters, sync vs async guidance, 5 min / 6 h limits |
| 8 | Switch, While, Parallel, Assign, Stage File | Stage File and Parallel read in detail; Wait and Notification read; Switch, While, Assign, Logger, Data Stitch have **no dedicated page reached** (palette entry only) |
| 9 | Pagination, batching, retry, duplicates | Fusion REST pagination, schedule parameters, stage-file segments, REST 504 retry, invoke retry logic, fan-out guidance. **Not found:** built-in duplicate prevention, adapter-level pagination, connection-level retry |
| 10 | XSLT, XPath, lookups | Lookups and XSLT editing read; mapper function reference and XPath/XSLT version **not read** |
| 11 | Fusion 26D / 27A | 26D landing and REST pages read; **27A URLs serve 26D content** — no 27A documentation exists at the time of reading |
| 12 | FSCR and Oracle GitHub | FSCR = *Oracle Fusion Setup and Configuration Registry* (github.com/oracle, UPL-1.0): sample/reference material, 26D+, not a product feature, no Oracle Integration content; the announcing blog returned HTTP 403. Only official OIC sample found: the archived "parking lot" repository (UPL-1.0) |

Conflicts between Oracle pages are kept as caveats, not resolved: Stage File *Read Entire File* is recommended under 10 MB on the action page but limited to 100 MB on the limits page; Notification size is 1 MB on the action page but 500 KB body / 2 MB total on the limits page; the catch-all is described through "raise error" on the Scope page and "re-throw fault" on its own page. The design checks use the stricter figure.

## 3. Documentation-verified vs archive-verified
See [capability-matrix.md](../oic-architecture-designer/references/capability-matrix.md). In short: only receive/reply/invoke/map/stage file/for/try-catch/logger are **archive-verified**; switch, while, parallel, assign, wait, notification, throw/re-throw, stop, callback, child-integration, data stitch and the global fault handler are **documentation-verified only** — the designer and renderer support them, but the extractor reports them as `unknown` until an archive shows their XML.

## 4. Pattern library (18 patterns)
Authority is stated per pattern: **kb** (sequence described in primary documentation: ESS chain, export submit), **design-heuristic** (documented blocks, judgement composition), **official-sample** (parking-lot). Predicates now include mechanism (FBDI/HDL/ESS/BIP/REST/event/Atom/extract), file size, pagination, routing, fan-out, run time and duplicate prevention. Every pattern is exercised by an end-to-end scenario.

## 5. JSON Schema validator review
Differential test against the reference `jsonschema` implementation on all four complete schemas: keyword audit (no unsupported keyword), valid corpus (IAR models, designed models, requirements, mapping, KB) and **22,781 systematic mutations** (null/wrong type/empty/oversize/deleted/extra property/duplicated item/enum swaps at every node): **0 disagreements** (the default test run samples 3,802; `OIC_FULL_DIFF=1` runs all).

## 6. End-to-end review of 28 requirements
23 designed + 5 negative (blocked). Domains: ERP 11, HCM 6, SCM 6 designed. Each run produced requirements check → model → review → guide → scenarios → diagram (rendered in Chrome: 0 label collisions, node counts match the model), then 40+ cross-artefact consistency checks (`oic_iar/consistency.py`). The consistency checker itself is tested for sensitivity (injected defects are caught).

| Scenario | Pattern | Authority | Recommendations | Review finding ids |
|---|---|---|---|---|
| erp-01-ap-invoices-fbdi | `file-to-erp-fbdi` | design-heuristic | 10 | open-items, unguarded |
| erp-02-supplier-rest-sync | `rest-sync-proxy` | design-heuristic | 10 | open-items, unguarded |
| erp-03-gl-journals-large | `file-to-erp-fbdi` | design-heuristic | 10 | open-items, unguarded |
| erp-04-bip-extract | `erp-bip-export-submit` | kb | 7 | open-items, unguarded |
| erp-05-bip-deliver | `erp-export-deliver` | design-heuristic | 10 | open-items, unguarded |
| erp-06-ess-chain | `erp-ess-job-chain` | kb | 10 | open-items, unguarded |
| erp-07-po-event | `event-driven-forward` | design-heuristic | 9 | open-items, unguarded |
| erp-08-invoice-pull-paginated | `paginated-api-pull` | design-heuristic | 13 | open-items, unguarded |
| erp-09-db-to-erp-agent | `scheduled-api-sync` | design-heuristic | 14 | adapter-unverified, diagnostic, open-items, unguarded |
| erp-11-sync-front-async | `sync-front-async-child` | design-heuristic | 7 | open-items, sync-duration |
| erp-12-rates-file | `file-to-api-per-record` | design-heuristic | 12 | open-items, unguarded |
| hcm-01-workers-hdl | `file-to-hcm-hdl` | design-heuristic | 9 | open-items, unguarded |
| hcm-02-new-hire-sync | `rest-sync-proxy` | design-heuristic | 10 | open-items, unguarded |
| hcm-03-atom-feed | `hcm-atom-feed-to-api` | design-heuristic | 11 | open-items, unguarded |
| hcm-04-extract-sftp | `hcm-extract-to-sftp` | design-heuristic | 10 | open-items, unguarded |
| hcm-05-absence-async | `rest-async-receive` | design-heuristic | 10 | open-items, unguarded |
| hcm-06-country-routing | `route-by-condition` | design-heuristic | 12 | open-items, unguarded |
| scm-01-item-bulk-fbdi | `file-to-erp-fbdi` | design-heuristic | 10 | open-items, unguarded |
| scm-02-onhand-sync | `rest-sync-proxy` | design-heuristic | 10 | open-items, unguarded |
| scm-03-so-fanout | `parallel-multi-target` | design-heuristic | 12 | open-items, unguarded |
| scm-04-shipment-soap | `rest-sync-proxy` | design-heuristic | 9 | open-items, unguarded |
| scm-05-asn-large-file | `file-to-api-segments` | design-heuristic | 12 | open-items, unguarded |
| scm-06-resilient-intake | `persist-then-process-intake` | official-sample | 13 | adapter-unverified, diagnostic, open-items, unguarded |

Blocked as intended (each stops with the documented reason): synchronous run of 8 minutes (5-minute limit), 7-way parallel fan-out (5-branch limit), 3 GB SFTP file (1 GB read limit), ERP/SCM events via private endpoint (not supported), and an under-specified Fusion integration (no trigger, no mechanism).

### Defects the review found in this project (all fixed)
1. A source was demanded for event-triggered and ESS/BIP job flows that have none.
2. A synchronous API was designed as a plain proxy even when the run takes over 2 minutes; the async-child pattern now takes over.
3. A generic pattern outranked the mechanism-specific one (HCM Atom feed); mechanism-specific patterns now win.
4. The routing pattern lacked a Return for synchronous flows and never used the target meant for the otherwise branch.
5. A target used only by a child flow vanished silently; it is now reported.
6. The guide omitted the pattern's constraints and open items.
7. Connections for one system appeared twice (trigger and invoke); they are merged ("both"); a response map was labelled "trigger response"; public endpoints showed access "unknown".
8. Two patterns were over-labelled as documentation-backed (authority downgraded) and one design note rested on a search summary (removed).
9. Release-scan false positives (a REST version path read as an IP address).

## 7. Not done / limits
Mapper function reference, HDL and FBDI specifics, ESS parameters, BIP limits, default Fusion REST page size, scope-handler precedence, credential storage, duplicate-prevention features and Switch/While/Assign pages are still unverified and listed as knowledge-base gaps. Pattern designs are proposals; none was run in an Oracle Integration instance.
