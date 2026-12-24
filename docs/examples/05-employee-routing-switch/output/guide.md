# Employee change routing: implementation guide

> **DRAFT, generated 2026-12-24 from requirements.** This guide has not been validated in an Oracle Integration instance. Items marked **TBD**, **UNVERIFIED** or *to confirm* must be resolved before relying on them. Statements marked `[kb-id]` are paraphrases of Oracle documentation listed in section 10; everything else is derived from the model or is a design judgement and says so.

**Review status:** `warnings`, 5 finding(s), 12 recommendation(s). See section 8.

## 1. Summary
- **Purpose:** Receive employee changes from the portal and route them by country: US to Oracle HCM, UK to the UK payroll API, others to a review queue API.
- **Integration style:** appDrivenOrchestration
- **Message exchange:** sync
- **Target Oracle Integration version:** 26.01
- **Diagram:** `diagram.html` (HTML with embedded SVG; export SVG/PNG from its toolbar)
- **Design pattern:** `route-by-condition`: Route a message to different targets by condition (authority: **design heuristic built from documented blocks**; see section 6 for constraints)

## 2. Flow at a glance

| # | Action | Kind | Connection | Status |
|---|---|---|---|---|
| 1 | REST trigger | trigger | c_trigger | proposed |
| 2 | Switch1 | switch |  | proposed |
| 3 | &nbsp;&nbsp;&nbsp;&nbsp;Map to Fusion HCM | map |  | proposed |
| 4 | &nbsp;&nbsp;&nbsp;&nbsp;Invoke Fusion HCM | invoke | c_target | proposed |
| 5 | &nbsp;&nbsp;&nbsp;&nbsp;Map to UK Payroll API | map |  | proposed |
| 6 | &nbsp;&nbsp;&nbsp;&nbsp;Invoke UK Payroll API | invoke | c_target2 | proposed |
| 7 | &nbsp;&nbsp;&nbsp;&nbsp;Map to Review Queue API | map |  | proposed |
| 8 | &nbsp;&nbsp;&nbsp;&nbsp;Invoke Review Queue API | invoke | c_target3 | proposed |
| 9 | Return | return |  | proposed |

## 3. Prerequisites: connections

| Connection | Adapter | Used as | Evidence | Access | Documented security options |
|---|---|---|---|---|---|
| REST trigger (c_trigger) | rest | trigger | documentation: verified; archive type id observed | unknown | Trigger security options are Basic Auth, OAuth token-based and JWT-based authentication over enforced HTTPS; CORS is supported. [adapter.rest.trigger-security] |
| Fusion HCM (c_target) | oracle-hcm-cloud | invoke | documentation: verified; archive type id not observed | publicInternet | HCM adapter security policies: Username Password Token (with or without PGP key support), OAuth Authorization Code Credentials and OAuth using JWT User Assertion. [adapter.hcm.security] |
| UK Payroll API (c_target2) | rest | invoke | documentation: verified; archive type id observed | publicInternet | Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. [adapter.rest.invoke-security] |
| Review Queue API (c_target3) | rest | invoke | documentation: verified; archive type id observed | publicInternet | Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. [adapter.rest.invoke-security] |

Create each connection under Integrations > Connections, choose a security policy from the options above, and test it. **Do not record credentials in this document, in mappings or in logs.**

## 4. Build steps

Open Integrations, create an integration of the style in section 1, then add actions in the order below. Actions come from the canvas action groups documented in [actions.palette]. Adapter-specific screens are not reproduced here; follow the linked adapter guide for each connection.

- **Step 1.** Add the trigger connection 'REST trigger'. Configure: connection **REST trigger**. [adapter.rest.roles] [adapter.rest.trigger-security] [adapter.rest.limits] [adapter.rest.restrictions]
  - **TBD:** select operation / endpoint configuration
- **Step 2.** Add action **Switch** (Logic group) named 'Switch1'. [actions.switch]
  - **TBD:** routing expressions and the behaviour of the Otherwise branch
  - **Step 3.** Add action **Map** (Actions group) named 'Map to Fusion HCM'. Configure: produce the request for **Fusion HCM**.
    - **TBD:** source-to-target mapping (see mapping specification)
  - **Step 4.** Add an invoke 'Invoke Fusion HCM'. Configure: connection **Fusion HCM**. [adapter.hcm.operations] [adapter.hcm.security] [adapter.hcm.restrictions]
    - **TBD:** select operation / endpoint configuration
  - **Step 5.** Add action **Map** (Actions group) named 'Map to UK Payroll API'. Configure: produce the request for **UK Payroll API**.
    - **TBD:** source-to-target mapping (see mapping specification)
  - **Step 6.** Add an invoke 'Invoke UK Payroll API'. Configure: connection **UK Payroll API**. [adapter.rest.roles] [adapter.rest.invoke-security] [adapter.rest.payloads] [adapter.rest.private] [adapter.rest.retry-504]
    - **TBD:** select operation / endpoint configuration
  - **Step 7.** Add action **Map** (Actions group) named 'Map to Review Queue API'. Configure: produce the request for **Review Queue API**.
    - **TBD:** source-to-target mapping (see mapping specification)
  - **Step 8.** Add an invoke 'Invoke Review Queue API'. Configure: connection **Review Queue API**. [adapter.rest.roles] [adapter.rest.invoke-security] [adapter.rest.payloads] [adapter.rest.private] [adapter.rest.retry-504]
    - **TBD:** select operation / endpoint configuration
- **Step 9.** Add action **Return** (End group) named 'Return'.
  - **TBD:** response mapping to the trigger


Finally save, activate, and test (section 7).

## 5. Source-to-target mappings

**No mapping specification supplied: all mappings are UNVERIFIED.** Provide a schema or sample for each endpoint (XSD, WSDL, OpenAPI, sample JSON/XML, CSV header), build catalogs with `field_catalog.py`, and verify a mapping specification with `check_mapping.py`.
- Map producing **Fusion HCM** (`n4`): TBD
- Map producing **UK Payroll API** (`n7`): TBD
- Map producing **Review Queue API** (`n10`): TBD

## 6. Fault handling, recovery and security

**Constraints of the chosen pattern** [actions.switch] [adapter.rest.roles]

- Routing expressions are written in the expression builder; an otherwise branch is always modelled.

**Fault Handling**

- Invoke actions outside any scope with a fault handler: decide per action whether a failure should abort the run, be logged and skipped, or be returned to the caller, then wrap it in a scope accordingly. *(design-heuristic)* [actions.scope]
- A failure notification was requested but the design has no Notification action; add one (To/From/Subject and body are configurable) in the fault path. *(oracle-documented)* [actions.notification]
- Consider a global fault handler to return business faults to the caller or to log before the error hospital; it needs an invoke connection, ends in Re-throw Fault (or Stop to swallow the error), and exposes the fault name, faulted action and flow id. *(oracle-documented)* [actions.global-fault-handler] [fault.global.content] [fault.global.runtime]

**Recovery**

- Synchronous flows cannot be resubmitted from the Errors page; the caller must be told to retry, and the target operation should tolerate repeats. *(oracle-documented)* [errors.resubmit]

**Security**

- Keep the tracing level at Production for normal operation: Audit and Debug record payloads and can expose sensitive data; Debug is marked not recommended and resets after 24 hours. *(oracle-documented)* [tracing.levels]
- Connection 'REST trigger' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.trigger-security]
- Connection 'Fusion HCM' (oracle-hcm-cloud): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.hcm.security]
- Connection 'UK Payroll API' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.invoke-security]
- Connection 'Review Queue API' (rest): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.rest.invoke-security]

**Performance**

- Requests to a REST trigger above the service payload limit are rejected with HTTP 413; check the limit for your instance and move large content to attachments. *(oracle-documented)* [adapter.rest.limits]

**Observability**

- Add Logger actions at key points (and in fault handlers); they write to the activity stream. Note that Production tracing does not log invokes/loggers inside loops. *(oracle-documented)* [actions.logger] [tracing.levels]

## 7. Functional test scenarios

'Basis' says where each expected result comes from: *documented* (Oracle documentation, cited), *model-derived*, *inferred-from-documentation*, or *to-confirm-at-runtime* (nothing in the sources states it; record the observed result).

### TS-01: End-to-end happy path (high priority)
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
- The instance completes and the actions execute in the designed order: REST trigger -> Switch1 -> Return. (*model-derived*) 
- The target system holds the expected data. (*to-confirm-at-runtime*) 

### TS-n2-b3: Switch1: Route 1 (high priority)
*Objective:* Each route is taken for matching input.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Send input that satisfies: country = US.

*Expected result:*
- Only the actions of this branch run. (*model-derived*) 

### TS-n2-b6: Switch1: Route 2 (high priority)
*Objective:* Each route is taken for matching input.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Send input that satisfies: country = UK.

*Expected result:*
- Only the actions of this branch run. (*model-derived*) 

### TS-n2-b9: Switch1: Otherwise (high priority)
*Objective:* Each route is taken for matching input.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Send input that matches no routing expression.

*Expected result:*
- Only the actions of this branch run (the 'otherwise' branch is taken only if no routing expression resolves to true). (*documented*) [actions.switch]

### TS-c_trigger-AUTH: Trigger rejects unauthenticated calls (high priority)
*Objective:* The trigger is protected.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Call the endpoint without credentials.
2. Call it with invalid credentials.

*Expected result:*
- The call is rejected and no instance runs. (*to-confirm-at-runtime*) 
- The trigger offers Basic Auth, OAuth token-based or JWT-based authentication over HTTPS. (*documented*) [adapter.rest.trigger-security]

### TS-c_trigger-413: Trigger payload above the service limit (medium priority)
*Objective:* Oversized requests are refused cleanly.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.
- The payload limit for your instance (Service Limits page).

*Steps:*
1. Send a structured payload larger than the limit.

*Expected result:*
- The request is rejected with HTTP 413. (*documented*) [adapter.rest.limits]

### TS-SYNC-ERR: Caller behaviour on failure (high priority)
*Objective:* The caller receives a defined result when processing fails.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Force a failure in the target call.
2. Observe the response to the caller.

*Expected result:*
- The response follows the designed fault contract. (*to-confirm-at-runtime*) 
- The failed synchronous instance cannot be resubmitted from Errors. (*documented*) [errors.resubmit]

### TS-SEC-TRACE: No sensitive payloads in the activity stream (medium priority)
*Objective:* Production tracing does not expose payload data.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Run with sensitive test data at Production tracing.
2. Inspect the activity stream and downloaded logs.

*Expected result:*
- Audit and Debug record payloads and could expose sensitive data; Production does not record loop contents. (*documented*) [tracing.levels]

## 8. Architecture review

Status: **warnings**.

- **warning** `chk.diagnostic`: Incomplete implementation item: a failure notification is required, but the diagram has no Notification action. Add one in the fault path and decide the recipients.
- **warning** `chk.diagnostic`: Incomplete implementation item: the recovery approach 'manual' is required, but the diagram does not draw a recovery path. Describe and test it separately.
- **warning** `chk.diagnostic`: Incomplete implementation item: retry on transient failures is required, but the diagram has no retry logic. Configure retry on the invoke (see the retry recommendation).
- **warning** `chk.open-items`: 9 element(s) still have open items (see 'needs'); the design is not ready to build. (nodes: n1, n2, n4, n5, n7, n8, n10, n11, n12)
- **info** `chk.unguarded`: Invoke(s) not covered by a scope fault handler. (nodes: n5, n8, n11)

Checks performed: JSON Schema validation (mandatory); structural invariants (unique ids, connection references); trigger/response structure; fault-handler coverage of invokes; unsupported-construct and extraction-completeness scan; adapter verification against the knowledge base; requirement vs documented-behaviour conflicts (when requirements supplied); knowledge-base version applicability.

**Not checked:** runtime behaviour, performance and throughput; correctness of field mappings (unless a mapping specification is checked separately); limits not present in the knowledge base (see knowledge-base gaps); tenant configuration, permissions, network and certificates; business correctness of the requirements themselves.

> This is an automated review against a limited, cited knowledge base. 'no-findings' does not mean the design is correct or defect-free; it must still be built, tested and reviewed in an Oracle Integration instance.

## 9. Open items and assumptions

- REST trigger: select operation / endpoint configuration
- Switch1: routing expressions and the behaviour of the Otherwise branch
- Map to Fusion HCM: source-to-target mapping (see mapping specification)
- Invoke Fusion HCM: select operation / endpoint configuration
- Map to UK Payroll API: source-to-target mapping (see mapping specification)
- Invoke UK Payroll API: select operation / endpoint configuration
- Map to Review Queue API: source-to-target mapping (see mapping specification)
- Invoke Review Queue API: select operation / endpoint configuration
- Return: response mapping to the trigger
- Incomplete implementation item: a failure notification is required, but the diagram has no Notification action. Add one in the fault path and decide the recipients.
- Incomplete implementation item: the recovery approach 'manual' is required, but the diagram does not draw a recovery path. Describe and test it separately.
- Incomplete implementation item: retry on transient failures is required, but the diagram has no retry logic. Configure retry on the invoke (see the retry recommendation).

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

- `[adapter.rest.trigger-security]` Trigger security options are Basic Auth, OAuth token-based and JWT-based authentication over enforced HTTPS; CORS is supported. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.hcm.security]` HCM adapter security policies: Username Password Token (with or without PGP key support), OAuth Authorization Code Credentials and OAuth using JWT User Assertion. Source: [Oracle HCM Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/hcm-adapter/oracle-hcm-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched*
- `[adapter.rest.invoke-security]` Invoke security policies include HTTP Basic, several OAuth variants, AWS Signature V4, multi key, OCI signature, JWT assertions, resource principal session token, one-way and two-way SSL (mTLS via the agent) and unprotected APIs. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.palette]` The canvas offers actions grouped as Actions (assign, map, stage file, logger, notification, wait, data stitch and others), Logic (for each, parallel, scope, switch, while), Call (integration, publish event, OCI function, process and others), End (callback, fault return, return, stop) and Error Handling (re-throw fault, throw new fault). Source: [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.roles]` The REST adapter exposes an integration as a REST API (trigger) or consumes REST APIs (invoke); both support GET, PUT, POST, DELETE and PATCH, and a trigger can process requests asynchronously. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.limits]` Structured trigger requests above the service limit return HTTP 413 (attachments are not subject to that cap); outbound responses with attachments above 1 GB return 413. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary* Caveat: Numeric values are in the limits entries (limits.adapters.rest).
- `[adapter.rest.restrictions]` REST restrictions include: no TLS 1.3 inbound, no NTLM or digest authentication for invokes, query parameters are encoded automatically (do not pre-encode), async one-way triggers always return HTTP 201, the HTTP status cannot be customised for 204 or trigger errors, and JSON control characters U+0000-U+001F are not allowed. Source: [REST Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-restrctions.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.switch]` Switch routes through one or more branches ('routes') with routing expressions plus an 'otherwise' branch taken when none resolves to true; functions and lookups can be used in routes. Branch routes cannot be cut and pasted individually. Source: [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary* Caveat: No dedicated Switch page was reached; branch and nesting limits are not stated.
- `[adapter.hcm.operations]` The HCM Cloud adapter invokes business resource (REST) APIs, supports HCM Data Loader (HDL) bulk loading, HCM extracts delivered to UCM (needs a user-defined XML schema for a stage file), Atom feed subscription with scheduled polling, and a set of SOAP services; it supports private endpoints without an agent. Source: [Oracle HCM Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/hcm-adapter/oracle-hcm-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched*
- `[adapter.hcm.restrictions]` HCM restrictions: the SCIM REST API is not discoverable (use the REST adapter), UCM download is not supported, and Oracle Applications Cloud REST framework versions 6 and above are not supported by the adapter. Source: [Oracle HCM Cloud Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/hcm-adapter/oracle-hcm-cloud-restrctions.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.payloads]` Payloads can be JSON (homogeneous and multidimensional arrays), XML, binary or URL-form-encoded; multipart/mixed and multipart/form-data are supported in both directions; schema inputs are sample JSON, sample XML (up to 3 MB, one or no namespace), XSD in a ZIP, and OpenAPI/Swagger for invoke. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.private]` Private endpoints are supported for REST invoke only, not for triggers; the OCI Signature V1 and OCI Service Invocation policies do not support private endpoints. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.rest.retry-504]` By default the REST invoke retries HTTP 504 responses three times for synchronous calls; the option 'Disable Automatic Retries of HTTP 504 Errors' turns this off to avoid re-processing requests the endpoint already handled. Source: [REST Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/rest-adapter/rest-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.scope]` A scope groups child actions and invokes that can have their own fault handlers; elements defined in the parent are locally visible inside the scope, and scopes can be nested without a stated nesting limit. Source: [Manage a Group of Actions and Fault Handlers with a Scope Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/manage-group-actions-scope-action.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.notification]` Notification sends an email with To, From (an approved sender set under Settings > Notifications, otherwise a default no-reply address), Subject, Body, parameters referenced as {name}, and attachments; it is asynchronous and a send failure is not reported on the instance. Source: [Send Notification Emails During Stages of the Integration with a Notification Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/send-notification-emails-during-stages-integration-notification-action.html), retrieved 2026-12-24, *fetched-summary* Caveat: Size limit is stated as 1 MB total on this page but as a 500 KB body / 2 MB total limit on the service limits page; treat the stricter figure as the design limit.
- `[actions.global-fault-handler]` Global fault handling directs business faults back to the caller or applies business logic before faults reach the error handling framework; it requires an invoke connection, applies to synchronous, asynchronous and scheduled integrations, and is opened with the 'View Global Fault Handler' canvas icon. Source: [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[fault.global.content]` The global fault handler starts with a Re-throw Fault action that does not respond to the trigger; Switch, Stop and other actions can be added. The $GlobalFaultObject exposes fault, errorCode, reason and details, and the integration-only functions getFaultAsString, getFaultAsXML, getFaultName, getFaultedActionName, getFlowId and lookupValue are available. Source: [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[fault.global.runtime]` Global fault handling runs only if the flow fails; if the global handler handles the error (for example by ending in Stop) the instance shows as Succeeded and nothing is sent to the error handling framework. Source: [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[errors.resubmit]` Oracle Integration does not resubmit automatically; resubmission is manual (single or bulk), only asynchronous faulted instances are recoverable, synchronous flows cannot be resubmitted, scheduled flows with schedule parameters are nonrecoverable, at most ten resubmissions apply per instance, a recovered instance may restart at its last wait/dehydration point, and discarded messages cannot be resubmitted. Source: [Resubmit Failed Messages](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/resubmit-failed-messages.html), retrieved 2026-12-24, *fetched-summary*
- `[tracing.levels]` Tracing levels are Production (activity stream kept 32 days; loop contents and invoke/logger inside loops are not logged), Audit (adds trigger and invoke payloads; 8 days) and Debug (all payloads and loop actions, up to 1000 iterations; 24 hours then reset to Production; marked not recommended). Source: [Activate an Integration](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/activate-integration.html), retrieved 2026-12-24, *fetched-summary* Caveat: Audit and Debug can expose sensitive payload data.
- `[actions.logger]` Logger writes static or variable-populated text to the activity stream and logs. Source: [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary*
