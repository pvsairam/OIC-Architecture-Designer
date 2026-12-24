# Sales order distribution — implementation guide

> **DRAFT, generated 2026-12-24 from requirements.** This guide has not been validated in an Oracle Integration instance. Items marked **TBD**, **UNVERIFIED** or *to confirm* must be resolved before relying on them. Statements marked `[kb-id]` are paraphrases of Oracle documentation listed in section 10; everything else is derived from the model or is a design judgement and says so.

**Review status:** `warnings` — 2 finding(s), 12 recommendation(s). See section 8.

## 1. Summary
- **Purpose:** Receive a sales order asynchronously and deliver it at the same time to the warehouse, transport and customer-notification APIs.
- **Integration style:** appDrivenOrchestration
- **Message exchange:** async
- **Target Oracle Integration version:** 26.01
- **Diagram:** `diagram.html` (HTML with embedded SVG; export SVG/PNG from its toolbar)
- **Design pattern:** `parallel-multi-target` — Deliver to several targets at the same time (authority: **design heuristic built from documented blocks**; see section 6 for constraints)

## 2. Flow at a glance

| # | Action | Kind | Connection | Status |
|---|---|---|---|---|
| 1 | REST trigger | trigger | c_trigger | proposed |
| 2 | Parallel1 | parallel |  | proposed |
| 3 | &nbsp;&nbsp;&nbsp;&nbsp;WMS API | map |  | proposed |
| 4 | &nbsp;&nbsp;&nbsp;&nbsp;WMS API | invoke | c_target | proposed |
| 5 | &nbsp;&nbsp;&nbsp;&nbsp;TMS API | map |  | proposed |
| 6 | &nbsp;&nbsp;&nbsp;&nbsp;TMS API | invoke | c_target2 | proposed |
| 7 | &nbsp;&nbsp;&nbsp;&nbsp;Customer Notification API | map |  | proposed |
| 8 | &nbsp;&nbsp;&nbsp;&nbsp;Customer Notification API | invoke | c_target3 | proposed |

## 3. Prerequisites: connections

| Connection | Adapter | Used as | Evidence | Access | Documented security options |
|---|---|---|---|---|---|
| REST trigger (c_trigger) | rest | trigger | documentation: verified; archive type id observed | unknown | Trigger security options are Basic Auth, OAuth token-based and JWT-based authentication over enforced HTTPS; CORS is supported. [adapter.rest.trigger-security] |
| WMS API (c_target) | rest | invoke | documentation: verified; archive type id observed | publicInternet | Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. [adapter.rest.invoke-security] |
| TMS API (c_target2) | rest | invoke | documentation: verified; archive type id observed | publicInternet | Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. [adapter.rest.invoke-security] |
| Customer Notification API (c_target3) | rest | invoke | documentation: verified; archive type id observed | publicInternet | Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. [adapter.rest.invoke-security] |

Create each connection under Integrations > Connections, choose a security policy from the options above, and test it. **Do not record credentials in this document, in mappings or in logs.**

## 4. Build steps

Open Integrations, create an integration of the style in section 1, then add actions in the order below. Actions come from the canvas action groups documented in [actions.palette]. Adapter-specific screens are not reproduced here; follow the linked adapter guide for each connection.

- **Step 1.** Add the trigger connection 'REST trigger'. Configure: connection **REST trigger**. [adapter.rest.roles] [adapter.rest.trigger-security] [adapter.rest.limits] [adapter.rest.restrictions]
  - **TBD:** select operation / endpoint configuration
- **Step 2.** Add action **Parallel** (Logic group) named 'Parallel1'. [actions.parallel] [actions.parallel.faults] [limits.parallel]
  - **TBD:** error strategy per branch (no branch-specific fault handling is available; use a scope inside the branch)
  - **Step 3.** Add action **Map** (Actions group) named 'WMS API'. Configure: produce the request for **WMS API**.
    - **TBD:** source-to-target mapping (see mapping specification)
  - **Step 4.** Add an invoke 'WMS API'. Configure: connection **WMS API**. [adapter.rest.roles] [adapter.rest.invoke-security] [adapter.rest.payloads] [adapter.rest.private] [adapter.rest.retry-504]
    - **TBD:** select operation / endpoint configuration
  - **Step 5.** Add action **Map** (Actions group) named 'TMS API'. Configure: produce the request for **TMS API**.
    - **TBD:** source-to-target mapping (see mapping specification)
  - **Step 6.** Add an invoke 'TMS API'. Configure: connection **TMS API**. [adapter.rest.roles] [adapter.rest.invoke-security] [adapter.rest.payloads] [adapter.rest.private] [adapter.rest.retry-504]
    - **TBD:** select operation / endpoint configuration
  - **Step 7.** Add action **Map** (Actions group) named 'Customer Notification API'. Configure: produce the request for **Customer Notification API**.
    - **TBD:** source-to-target mapping (see mapping specification)
  - **Step 8.** Add an invoke 'Customer Notification API'. Configure: connection **Customer Notification API**. [adapter.rest.roles] [adapter.rest.invoke-security] [adapter.rest.payloads] [adapter.rest.private] [adapter.rest.retry-504]
    - **TBD:** select operation / endpoint configuration

Finally save, activate, and test (section 7).

## 5. Source-to-target mappings

**No mapping specification supplied: all mappings are UNVERIFIED.** Provide a schema or sample for each endpoint (XSD, WSDL, OpenAPI, sample JSON/XML, CSV header), build catalogs with `field_catalog.py`, and verify a mapping specification with `check_mapping.py`.
- Map producing **WMS API** (`n4`): TBD
- Map producing **TMS API** (`n7`): TBD
- Map producing **Customer Notification API** (`n10`): TBD

## 6. Fault handling, recovery and security

**Constraints of the chosen pattern** [actions.parallel] [actions.parallel.faults] [limits.parallel]

- A parallel action allows at most five branches, no parallel inside loops, and no branch-specific fault handling (use a scope inside the branch or the global fault handler).

**Fault Handling**

- Invoke actions outside any scope with a fault handler: decide per action whether a failure should abort the run, be logged and skipped, or be returned to the caller, then wrap it in a scope accordingly. *(design-heuristic)* [actions.scope]
- A failure notification was requested but the design has no Notification action; add one (To/From/Subject and body are configurable) in the fault path. *(oracle-documented)* [actions.notification]
- Consider a global fault handler to return business faults to the caller or to log before the error hospital; it needs an invoke connection, ends in Re-throw Fault (or Stop to swallow the error), and exposes the fault name, faulted action and flow id. *(oracle-documented)* [actions.global-fault-handler] [fault.global.content] [fault.global.runtime]

**Recovery**

- Asynchronous faulted instances can be resubmitted manually from the Errors page (no automatic resubmission, at most ten times per instance, within a recovery window set by service limits). *(oracle-documented)* [errors.resubmit]

**Security**

- Keep the tracing level at Production for normal operation: Audit and Debug record payloads and can expose sensitive data (classify the data to decide); Debug is marked not recommended and resets after 24 hours. *(oracle-documented)* [tracing.levels]
- Connection 'REST trigger' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.trigger-security]
- Connection 'WMS API' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.invoke-security]
- Connection 'TMS API' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.invoke-security]
- Connection 'Customer Notification API' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.invoke-security]

**Performance**

- Requests to a REST trigger above the service payload limit are rejected with HTTP 413; check the limit for your instance and move large content to attachments. *(oracle-documented)* [adapter.rest.limits]

**Observability**

- Add Logger actions at key points (and in fault handlers); they write to the activity stream. Note that Production tracing does not log invokes/loggers inside loops. *(oracle-documented)* [actions.logger] [tracing.levels]

## 7. Functional test scenarios

'Basis' says where each expected result comes from: *documented* (Oracle documentation, cited), *model-derived*, *inferred-from-documentation*, or *to-confirm-at-runtime* (nothing in the sources states it; record the observed result).

### TS-01 — End-to-end happy path (high priority)
*Objective:* Valid input flows through every action in order.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.
- A representative valid input (message or file) is available.

*Steps:*
1. Start the integration (call the trigger endpoint).
2. Watch the run in Monitoring > Integrations > Instances.
3. Compare the data received by each target with the input.

*Expected result:*
- The instance completes and the actions execute in the designed order: REST trigger -> Parallel1. — *model-derived* 
- The target system holds the expected data. — *to-confirm-at-runtime* 

### TS-n2-P — Parallel1: all branches (high priority)
*Objective:* All branches finish before the flow continues.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Run with all targets available.
2. Make one target fail (non-production).

*Expected result:*
- The main flow resumes only after every branch has finished. — *documented* [actions.parallel.faults]
- A failing branch has no branch-specific fault handler; the failure is handled by a scope inside the branch or the global fault handler. — *documented* [actions.parallel.faults]
- Targets that succeeded are not rolled back. — *to-confirm-at-runtime* 

### TS-c_trigger-AUTH — Trigger rejects unauthenticated calls (high priority)
*Objective:* The trigger is protected.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Call the endpoint without credentials.
2. Call it with invalid credentials.

*Expected result:*
- The call is rejected and no instance runs. — *to-confirm-at-runtime* 
- The trigger offers Basic Auth, OAuth token-based or JWT-based authentication over HTTPS. — *documented* [adapter.rest.trigger-security]

### TS-c_trigger-413 — Trigger payload above the service limit (medium priority)
*Objective:* Oversized requests are refused cleanly.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.
- The payload limit for your instance (Service Limits page).

*Steps:*
1. Send a structured payload larger than the limit.

*Expected result:*
- The request is rejected with HTTP 413. — *documented* [adapter.rest.limits]

### TS-REC — Resubmit a failed asynchronous instance (high priority)
*Objective:* Recovery works as documented.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.
- A faulted, recoverable instance.

*Steps:*
1. Open Errors, select the failed instance and resubmit.
2. Repeat until the resubmission count would exceed ten.

*Expected result:*
- Resubmission is manual and the instance is tracked on its details page. — *documented* [errors.resubmit]
- An eleventh resubmission is not possible. — *documented* [errors.resubmit]

### TS-SEC-TRACE — No sensitive payloads in the activity stream (medium priority)
*Objective:* Production tracing does not expose payload data.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Run with sensitive test data at Production tracing.
2. Inspect the activity stream and downloaded logs.

*Expected result:*
- Audit and Debug record payloads and could expose sensitive data; Production does not record loop contents. — *documented* [tracing.levels]

## 8. Architecture review

Status: **warnings**.

- **warning** `chk.open-items` — 8 element(s) still have open items (see 'needs'); the design is not ready to build. (nodes: n1, n2, n4, n5, n7, n8, n10, n11)
- **info** `chk.unguarded` — Invoke(s) not covered by a scope fault handler. (nodes: n5, n8, n11)

Checks performed: JSON Schema validation (mandatory); structural invariants (unique ids, connection references); trigger/response structure; fault-handler coverage of invokes; unsupported-construct and extraction-completeness scan; adapter verification against the knowledge base; requirement vs documented-behaviour conflicts (when requirements supplied); knowledge-base version applicability.

**Not checked:** runtime behaviour, performance and throughput; correctness of field mappings (unless a mapping specification is checked separately); limits not present in the knowledge base (see knowledge-base gaps); tenant configuration, permissions, network and certificates; business correctness of the requirements themselves.

> This is an automated review against a limited, cited knowledge base. 'no-findings' does not mean the design is correct or defect-free; it must still be built, tested and reviewed in an Oracle Integration instance.

## 9. Open items and assumptions

- REST trigger: select operation / endpoint configuration
- Parallel1: error strategy per branch (no branch-specific fault handling is available; use a scope inside the branch)
- WMS API: source-to-target mapping (see mapping specification)
- WMS API: select operation / endpoint configuration
- TMS API: source-to-target mapping (see mapping specification)
- TMS API: select operation / endpoint configuration
- Customer Notification API: source-to-target mapping (see mapping specification)
- Customer Notification API: select operation / endpoint configuration

Knowledge-base gaps (researched but not found; do not fill from memory):
- Dedicated Oracle pages for Switch, While, Assign, Logger and Data Stitch (options, limits, nesting) were not reached; only the action list entries are verified.
- Precedence between named fault handlers and the catch-all inside one scope.
- What happens after a fault handler that re-throws or throws a new fault completes, other than termination via Re-throw Fault.
- Fault propagation from for-each iterations or parallel branches into scope handlers, and from child to parent integrations.
- The full fault object definition and the error hospital page.
- Capabilities of the MySQL, PostgreSQL, Database Cloud Service and Autonomous database adapters; security policies of the Oracle AI Database adapter.
- Archive type identifiers (applicationTypeRef) for every adapter except rest and ftp.
- ERP adapter REST/SOAP operation tables and the ESS callback payload fields (outside the text read).
- HCM business events, HDL file-size limits and HDL zip requirements on the HCM adapter pages.
- Fusion 26D guides for FBDI (Financials, SCM, Procurement), HCM Data Loader, ESS ErpIntegrationService, ReportService and BI Publisher limits: the book indexes are script-rendered and the linked lookups returned HTTP 403.
- Default and maximum REST page size, REST rate or concurrency guidance, If-Match handling.
- Release 27A: the 27a URLs serve 26D content at the time of reading; no 27A-specific documentation was found.
- Contents of the FSCR skills, SKILLS_TAXONOMY and security notes (only the README and licence were read).
- Per-edition limit tables other than data retention; the Robotic Process Automation, Decisions and Process Automation limit pages were not read.
- Maximum number of connections per instance, connectivity agents per tenancy, and a general REST API rate limit (not stated on the pages read).
- Idempotency and duplicate-prevention guidance, connection-level retry settings, adapter-level pagination or batching settings, and an 'Understand integration patterns' page were not found; do not assert them.
- How connection credentials are stored or encrypted at rest (not stated on the pages read).
- Data-in-transit and data-at-rest statements for the service as a whole.
- Certificate expiry warnings and renewal behaviour.
- The mapper function reference (XPath function groups, operators) and the supported XSLT/XPath version are in a separate mapper guide that was not read.

## 10. Sources

Retrieved from docs.oracle.com; verification level shows how the page was read. The documentation is continuously updated; confirm each point against the release you run.

- `[adapter.rest.trigger-security]` Trigger security options are Basic Auth, OAuth token-based and JWT-based authentication over enforced HTTPS; CORS is supported. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.invoke-security]` Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.palette]` The canvas offers actions grouped as Actions (assign, map, stage file, logger, notification, wait, data stitch and others), Logic (for each, parallel, scope, switch, while), Call (integration, publish event, OCI function, process and others), End (callback, fault return, return, stop) and Error Handling (re-throw fault, throw new fault). — [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.roles]` The REST adapter exposes an integration as a REST API (trigger) or consumes REST APIs (invoke); both support GET, PUT, POST, DELETE and PATCH, and a trigger can process requests asynchronously. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.limits]` Structured trigger requests above the service limit return HTTP 413 (attachments are not subject to that cap); outbound responses with attachments above 1 GB return 413. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary* — caveat: Numeric values are in the limits entries (limits.adapters.rest).
- `[adapter.rest.restrictions]` REST restrictions include: no TLS 1.3 inbound, no NTLM or digest authentication for invokes, query parameters are encoded automatically (do not pre-encode), async one-way triggers always return HTTP 201, the HTTP status cannot be customised for 204 or trigger errors, and JSON control characters U+0000-U+001F are not allowed. — [REST Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-restrctions.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.parallel]` A Parallel action runs up to five branches at the same time and merges them at their end; it works in synchronous and asynchronous integrations, cannot be nested in another parallel, for-each, while or stage-file chunking, and allows only map, scope, switch, logger, JavaScript, B2B and notification actions and invokes inside branches. — [Process Tasks in Parallel with a Parallel Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/process-tasks-parallel-parallel-action.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.parallel.faults]` Branches have no independent fault handling (use a scope inside the branch or the global fault handler) and no branch-specific timeouts; 'Enable Retry' retries the parallel action on a branch error, and the main flow waits until all branches finish. — [Process Tasks in Parallel with a Parallel Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/process-tasks-parallel-parallel-action.html), retrieved 2026-12-24, *fetched-summary*
- `[limits.parallel]` A parallel action has at most five branches; branches consume synchronous concurrency slots (a three-branch parallel needs two extra). — [Component: Integrations (service limits)](https://docs.oracle.com/en/cloud/paas/application-integration/oracle-integration-oci/component-integrations.html), retrieved 2026-12-24, *fetched*
- `[adapter.rest.payloads]` Payloads can be JSON (homogeneous and multidimensional arrays), XML, binary or URL-form-encoded; multipart/mixed and multipart/form-data are supported in both directions; schema inputs are sample JSON, sample XML (up to 3 MB, one or no namespace), XSD in a ZIP, and OpenAPI/Swagger for invoke. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.private]` Private endpoints are supported for REST invoke only, not for triggers; the OCI Signature V1 and OCI Service Invocation policies do not support private endpoints. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.retry-504]` By default the REST invoke retries HTTP 504 responses three times for synchronous calls; the option 'Disable Automatic Retries of HTTP 504 Errors' turns this off to avoid re-processing requests the endpoint already handled. — [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.scope]` A scope groups child actions and invokes that can have their own fault handlers; elements defined in the parent are locally visible inside the scope, and scopes can be nested without a stated nesting limit. — [Manage a Group of Actions and Fault Handlers with a Scope Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/manage-group-actions-scope-action.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.notification]` Notification sends an email with To, From (an approved sender set under Settings > Notifications, otherwise a default no-reply address), Subject, Body, parameters referenced as {name}, and attachments; it is asynchronous and a send failure is not reported on the instance. — [Send Notification Emails During Stages of the Integration with a Notification Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/send-notification-emails-during-stages-integration-notification-action.html), retrieved 2026-12-24, *fetched-summary* — caveat: Size limit is stated as 1 MB total on this page but as a 500 KB body / 2 MB total limit on the service limits page; treat the stricter figure as the design limit.
- `[actions.global-fault-handler]` Global fault handling directs business faults back to the caller or applies business logic before faults reach the error handling framework; it requires an invoke connection, applies to synchronous, asynchronous and scheduled integrations, and is opened with the 'View Global Fault Handler' canvas icon. — [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[fault.global.content]` The global fault handler starts with a Re-throw Fault action that does not respond to the trigger; Switch, Stop and other actions can be added. The $GlobalFaultObject exposes fault, errorCode, reason and details, and the integration-only functions getFaultAsString, getFaultAsXML, getFaultName, getFaultedActionName, getFlowId and lookupValue are available. — [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[fault.global.runtime]` Global fault handling runs only if the flow fails; if the global handler handles the error (for example by ending in Stop) the instance shows as Succeeded and nothing is sent to the error handling framework. — [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[errors.resubmit]` Oracle Integration does not resubmit automatically; resubmission is manual (single or bulk), only asynchronous faulted instances are recoverable, synchronous flows cannot be resubmitted, scheduled flows with schedule parameters are nonrecoverable, at most ten resubmissions apply per instance, a recovered instance may restart at its last wait/dehydration point, and discarded messages cannot be resubmitted. — [Resubmit Failed Messages](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/resubmit-failed-messages.html), retrieved 2026-12-24, *fetched-summary*
- `[tracing.levels]` Tracing levels are Production (activity stream kept 32 days; loop contents and invoke/logger inside loops are not logged), Audit (adds trigger and invoke payloads; 8 days) and Debug (all payloads and loop actions, up to 1000 iterations; 24 hours then reset to Production; marked not recommended). — [Activate an Integration](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/activate-integration.html), retrieved 2026-12-24, *fetched-summary* — caveat: Audit and Debug can expose sensitive payload data.
- `[actions.logger]` Logger writes static or variable-populated text to the activity stream and logs. — [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary*
