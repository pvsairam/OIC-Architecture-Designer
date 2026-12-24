# Nightly supplier invoice import: implementation guide

> **DRAFT, generated 2026-12-24 from requirements.** This guide has not been validated in an Oracle Integration instance. Items marked **TBD**, **UNVERIFIED** or *to confirm* must be resolved before relying on them. Statements marked `[kb-id]` are paraphrases of Oracle documentation listed in section 10; everything else is derived from the model or is a design judgement and says so.

**Review status:** `warnings`, 4 finding(s), 10 recommendation(s). See section 8.

## 1. Summary
- **Purpose:** Load the nightly supplier invoice file from SFTP into Oracle Payables with file-based import.
- **Integration style:** scheduledOrchestration
- **Message exchange:** not applicable (scheduled run, no caller)
- **Target Oracle Integration version:** 26.01
- **Diagram:** `diagram.html` (HTML with embedded SVG; export SVG/PNG from its toolbar)
- **Design pattern:** `file-to-erp-fbdi`: File transferred to Oracle ERP/SCM Cloud through file-based data import (FBDI) (authority: **design heuristic built from documented blocks**; see section 6 for constraints)

## 2. Flow at a glance

| # | Action | Kind | Connection | Status |
|---|---|---|---|---|
| 1 | Schedule | scheduleTrigger |  | proposed |
| 2 | Invoke Partner SFTP | invoke | c_source | proposed |
| 3 | Map to Fusion ERP | map |  | proposed |
| 4 | Invoke Fusion ERP | invoke | c_target | proposed |

## 3. Prerequisites: connections

| Connection | Adapter | Used as | Evidence | Access | Documented security options |
|---|---|---|---|---|---|
| Partner SFTP (c_source) | ftp | invoke | documentation: verified; archive type id observed | publicInternet | Supported protocols are FTP, SFTP and FTP over SSL (implicit and explicit); SFTP supports host key, public key and multilevel authentication (PEM keys), and FTPS needs a PKCS12 certificate. [adapter.ftp.protocols] |
| Fusion ERP (c_target) | oracle-erp-cloud | invoke | documentation: verified; archive type id not observed | publicInternet | ERP Cloud adapter security policies are Username Password Token (with or without PGP key support), OAuth Authorization Code Credentials and OAuth using JWT User Assertion. [adapter.erp.security] |

Create each connection under Integrations > Connections, choose a security policy from the options above, and test it. **Do not record credentials in this document, in mappings or in logs.**

## 4. Build steps

Open Integrations, create an integration of the style in section 1, then add actions in the order below. Actions come from the canvas action groups documented in [actions.palette]. Adapter-specific screens are not reproduced here; follow the linked adapter guide for each connection.

- **Step 1.** Add a schedule 'Schedule'.
- **Step 2.** Add an invoke 'Invoke Partner SFTP'. Configure: connection **Partner SFTP**. [adapter.ftp.roles] [adapter.ftp.protocols] [adapter.ftp.formats] [adapter.ftp.size] [adapter.ftp.access] [adapter.ftp.restrictions]
  - **TBD:** select operation / endpoint configuration
- **Step 3.** Add action **Map** (Actions group) named 'Map to Fusion ERP'. Configure: produce the request for **Fusion ERP**.
  - **TBD:** source-to-target mapping (see mapping specification)
- **Step 4.** Add an invoke 'Invoke Fusion ERP'. Configure: connection **Fusion ERP**; operation **Import Bulk Data into Oracle ERP Cloud**. [adapter.erp.scope] [adapter.erp.security] [adapter.erp.operations] [adapter.erp.files] [adapter.erp.mtom] [adapter.erp.private] [adapter.erp.restrictions]
  - **TBD:** confirm operation parameters


Finally save, activate, and test (section 7).

## 5. Source-to-target mappings

Verification result: **ok** (5 verified, 0 unverified). Verification checks field existence, type compatibility and cardinality against the supplied catalogs only; it does not check business rules or transformation logic.

| Id | Source | Target | Rule | Detail |
|---|---|---|---|---|
| m1 | src/InvoiceNumber | tgt/invoice_ref | direct |  |
| m2 | src/SupplierCode | tgt/vendor_ref | lookup |  |
| m3 | src/InvoiceDate | tgt/doc_date | direct |  |
| m4 | src/Amount | tgt/total | direct |  |
| m5 | src/CurrencyCode | tgt/currency | direct |  |
- *inferred-type* (info): a field type was inferred from a sample, not a schema
- *inferred-type* (info): a field type was inferred from a sample, not a schema
- *inferred-type* (info): a field type was inferred from a sample, not a schema
- *inferred-type* (info): a field type was inferred from a sample, not a schema
- *inferred-type* (info): a field type was inferred from a sample, not a schema

## 6. Fault handling, recovery and security

**Constraints of the chosen pattern** [adapter.ftp.roles] [fusion.fbdi.invoke] [fusion.fbdi.callback] [adapter.erp.files] [adapter.erp.scope] [limits.adapters.ftp]

- The FBDI invoke operation, its ZIP/CSV/manifest input and the callback are documented; how the file reaches the invoke (for example mapping a file reference from the FTP adapter) is not documented in the pages read and must be confirmed.
- The import ZIP must contain a CSV data file and a manifest/properties file with the job name and parameters.
- Completion is signalled by a business event: build a separate callback integration (or enable the callback option).
- UCM uploads up to 1 GB are documented, but unzip/virus scan can fail on ERP size limits.

**Fault Handling**

- Invoke actions outside any scope with a fault handler: decide per action whether a failure should abort the run, be logged and skipped, or be returned to the caller, then wrap it in a scope accordingly. *(design-heuristic)* [actions.scope]
- A failure notification was requested but the design has no Notification action; add one (To/From/Subject and body are configurable) in the fault path. *(oracle-documented)* [actions.notification]
- Consider a global fault handler to return business faults to the caller or to log before the error hospital; it needs an invoke connection, ends in Re-throw Fault (or Stop to swallow the error), and exposes the fault name, faulted action and flow id. *(oracle-documented)* [actions.global-fault-handler] [fault.global.content] [fault.global.runtime]

**Recovery**

- Scheduled flows with schedule parameters are not recoverable through resubmit: design a re-run or reprocessing path (e.g. keep the input file until the run is confirmed). *(oracle-documented)* [errors.resubmit]

**Security**

- Keep the tracing level at Production for normal operation: Audit and Debug record payloads and can expose sensitive data; Debug is marked not recommended and resets after 24 hours. *(oracle-documented)* [tracing.levels]
- Connection 'Partner SFTP' (ftp): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.ftp.protocols]
- Connection 'Fusion ERP' (oracle-erp-cloud): choose the security policy from the documented list for this adapter; store credentials only in the Oracle Integration connection, never in mappings, lookups or logs. *(oracle-documented)* [adapter.erp.security]
- Prefer SFTP or FTP over SSL to plain FTP so data and credentials are encrypted in transit. *(design-heuristic)* [adapter.ftp.protocols]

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
1. Start the integration (run the schedule or use 'Submit now').
2. Watch the run in Monitoring > Integrations > Instances.
3. Compare the data received by each target with the input.

*Expected result:*
- The instance completes and the actions execute in the designed order: Schedule -> Invoke Partner SFTP -> Map to Fusion ERP -> Invoke Fusion ERP. (*model-derived*) 
- The target system holds the expected data. (*to-confirm-at-runtime*) 

### TS-n4-FBDI: FBDI import and completion callback (high priority)
*Objective:* The import completes and the callback fires.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.
- The callback integration is active.

*Steps:*
1. Upload a valid ZIP (CSV and manifest/properties).
2. Upload a ZIP with a bad row.

*Expected result:*
- Completion is reported through an ERP business event handled by the callback integration. (*documented*) [fusion.fbdi.invoke]
- Rejected rows are visible in the import job output. (*to-confirm-at-runtime*) 

### TS-RERUN: Re-run after a failed scheduled run (high priority)
*Objective:* The documented limitation on recovery is handled by design.

*Preconditions:*
- All connections in the guide are created and tested in the target environment.
- The integration is activated with Production tracing unless a test needs more detail.

*Steps:*
1. Fail a scheduled run.
2. Apply the chosen recovery approach (reprocessFile).

*Expected result:*
- Scheduled flows with schedule parameters cannot be resubmitted, so the chosen re-run path must restore the same outcome. (*documented*) [errors.resubmit]
- No record is lost or duplicated by the re-run. (*to-confirm-at-runtime*) 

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
- **warning** `chk.diagnostic`: Incomplete implementation item: the recovery approach 'reprocessFile' is required, but the diagram does not draw a recovery path. Describe and test it separately.
- **warning** `chk.open-items`: 3 element(s) still have open items (see 'needs'); the design is not ready to build. (nodes: n2, n3, n4)
- **info** `chk.unguarded`: Invoke(s) not covered by a scope fault handler. (nodes: n2, n4)

Checks performed: JSON Schema validation (mandatory); structural invariants (unique ids, connection references); trigger/response structure; fault-handler coverage of invokes; unsupported-construct and extraction-completeness scan; adapter verification against the knowledge base; requirement vs documented-behaviour conflicts (when requirements supplied); knowledge-base version applicability.

**Not checked:** runtime behaviour, performance and throughput; correctness of field mappings (unless a mapping specification is checked separately); limits not present in the knowledge base (see knowledge-base gaps); tenant configuration, permissions, network and certificates; business correctness of the requirements themselves.

> This is an automated review against a limited, cited knowledge base. 'no-findings' does not mean the design is correct or defect-free; it must still be built, tested and reviewed in an Oracle Integration instance.

## 9. Open items and assumptions

- Invoke Partner SFTP: select operation / endpoint configuration
- Map to Fusion ERP: source-to-target mapping (see mapping specification)
- Invoke Fusion ERP: confirm operation parameters
- Open item for pattern 'file-to-erp-fbdi': callback integration for import completion
- Incomplete implementation item: a failure notification is required, but the diagram has no Notification action. Add one in the fault path and decide the recipients.
- Incomplete implementation item: the recovery approach 'reprocessFile' is required, but the diagram does not draw a recovery path. Describe and test it separately.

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

- `[adapter.ftp.protocols]` Supported protocols are FTP, SFTP and FTP over SSL (implicit and explicit); SFTP supports host key, public key and multilevel authentication (PEM keys), and FTPS needs a PKCS12 certificate. Source: [FTP Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/ftp-adapter/ftp-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.erp.security]` ERP Cloud adapter security policies are Username Password Token (with or without PGP key support), OAuth Authorization Code Credentials and OAuth using JWT User Assertion. Source: [Oracle ERP Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched*
- `[actions.palette]` The canvas offers actions grouped as Actions (assign, map, stage file, logger, notification, wait, data stitch and others), Logic (for each, parallel, scope, switch, while), Call (integration, publish event, OCI function, process and others), End (callback, fault return, return, stop) and Error Handling (re-throw fault, throw new fault). Source: [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.ftp.roles]` The FTP adapter can be a trigger or an invoke and offers List, Read, Write, Download, Move and Delete file operations (all synchronous in integrations), NLST and descending-order listing, and polling with source, ignore and rejection directories and archive/move/delete after processing. Source: [FTP Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/ftp-adapter/ftp-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.ftp.formats]` Schema options are sample delimited (CSV with space, comma, semicolon, pipe or tab), XSD, sample XML and sample JSON (homogeneous arrays only); ZIP and GZIP, and PGP encrypt/decrypt/sign/verify, are supported. Source: [FTP Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/ftp-adapter/ftp-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary* Caveat: PGP processing in the adapter applies to publicly reachable servers; privately hosted servers need pre-processing outside the adapter.
- `[adapter.ftp.size]` Schema-less polling accepts files up to 1 GB and streaming is supported; schema-based inbound polling is limited to 100 MB. Source: [FTP Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/ftp-adapter/ftp-adapter-restrictions.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.ftp.access]` FTP servers can be reached over the public internet, through a private endpoint (no agent) or through a connectivity agent (needed for private SFTP/FTP servers; encryption supported). Source: [FTP Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/ftp-adapter/ftp-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.ftp.restrictions]` FTP restrictions include: two integrations cannot process the same folder, non-ASCII file names are unsupported for FTP/FTPS, detached-signature verification fails, IBM FTP servers are unsupported, and with the connectivity agent Unzip in Download File is unavailable. Source: [FTP Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/ftp-adapter/ftp-adapter-restrictions.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.erp.scope]` The Oracle ERP Cloud adapter covers ERP and, through the same adapter, Supply Chain Management and Procurement events and web services; no separate SCM adapter appears in the guides read. HCM integrations should use the HCM adapter even if HCM APIs show up in the ERP adapter. Source: [Oracle ERP Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.erp.operations]` The adapter invokes business (REST) objects with child resources and flexfields, dynamic REST endpoints through HATEOAS links, SOAP services, file upload to UCM, and subscribes to business events (including SCM, Procurement, Financials and PPM events); it cannot run SQL (use a BI Publisher report instead). Source: [Oracle ERP Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.erp.files]` File uploads go to UCM (MTOM by default, BASE64 fallback) and up to 1 GB can be uploaded, though unzip or virus scan can fail on ERP size limits; downloading files from UCM is not supported. Source: [Oracle ERP Cloud Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-restrctions.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.erp.mtom]` MTOM attachments are the default for ErpIntegrationService, ErpObjectAttachmentService and GenericSOAPService on new connections from release 25.02. Source: [Oracle ERP Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*, from OIC 25.02
- `[adapter.erp.private]` Private endpoints are supported without a connectivity agent but do not support ERP business events. Source: [Oracle ERP Cloud Adapter Capabilities](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-adapter-capabilities.html), retrieved 2026-12-24, *fetched-summary*
- `[adapter.erp.restrictions]` ERP adapter restrictions: the SubmitJobwithOutput operation is being deprecated (use ExportBulkData to submit BI Publisher jobs with a callback), and UCM download is not supported. Source: [Oracle ERP Cloud Adapter Restrictions](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/oracle-erp-cloud-restrctions.html), retrieved 2026-12-24, *fetched-summary*
- `[fusion.fbdi.invoke]` FBDI is invoked from the ERP adapter with 'Import Bulk Data into Oracle ERP Cloud': the input is a ZIP containing a CSV data file and a manifest/properties file with the job name and parameters; completion is reported by an ERP business event handled by a separate callback integration (or 'Enable Callback' on the Response page for new integrations). Source: [Invoke a File-Based Data Import (FBDI) Job](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/invoke-file-based-data-import-fbdi-job.html), retrieved 2026-12-24, *fetched-summary* Caveat: No FBDI file-size limit is stated on this page.
- `[fusion.fbdi.callback]` Several callback integrations for one FBDI job use a trigger that receives ERP business events (event 'ERP Integration Inbound') and filter on the document name in the payload. Source: [Use Multiple Callback Integrations for the Same FBDI Job](https://docs.oracle.com/en/cloud/paas/application-integration/erp-adapter/differentmultiple-callbacks-same-fbdi-job.html), retrieved 2026-12-24, *fetched-summary*
- `[limits.adapters.ftp]` FTP adapter: Read File and Download File up to 1 GB without a schema; with a schema 100 MB on cloud and private connections and 50 MB through the agent; Write File has no stated limit. Source: [Component: Adapters (service limits)](https://docs.oracle.com/en/cloud/paas/application-integration/oracle-integration-oci/component-adapters.html), retrieved 2026-12-24, *fetched*
- `[actions.scope]` A scope groups child actions and invokes that can have their own fault handlers; elements defined in the parent are locally visible inside the scope, and scopes can be nested without a stated nesting limit. Source: [Manage a Group of Actions and Fault Handlers with a Scope Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/manage-group-actions-scope-action.html), retrieved 2026-12-24, *fetched-summary*
- `[actions.notification]` Notification sends an email with To, From (an approved sender set under Settings > Notifications, otherwise a default no-reply address), Subject, Body, parameters referenced as {name}, and attachments; it is asynchronous and a send failure is not reported on the instance. Source: [Send Notification Emails During Stages of the Integration with a Notification Action](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/send-notification-emails-during-stages-integration-notification-action.html), retrieved 2026-12-24, *fetched-summary* Caveat: Size limit is stated as 1 MB total on this page but as a 500 KB body / 2 MB total limit on the service limits page; treat the stricter figure as the design limit.
- `[actions.global-fault-handler]` Global fault handling directs business faults back to the caller or applies business logic before faults reach the error handling framework; it requires an invoke connection, applies to synchronous, asynchronous and scheduled integrations, and is opened with the 'View Global Fault Handler' canvas icon. Source: [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[fault.global.content]` The global fault handler starts with a Re-throw Fault action that does not respond to the trigger; Switch, Stop and other actions can be added. The $GlobalFaultObject exposes fault, errorCode, reason and details, and the integration-only functions getFaultAsString, getFaultAsXML, getFaultName, getFaultedActionName, getFlowId and lookupValue are available. Source: [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[fault.global.runtime]` Global fault handling runs only if the flow fails; if the global handler handles the error (for example by ending in Stop) the instance shows as Succeeded and nothing is sent to the error handling framework. Source: [Add Global Fault Handling to Integrations](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/add-global-faults-orchestrated-integrations.html), retrieved 2026-12-24, *fetched-summary*
- `[errors.resubmit]` Oracle Integration does not resubmit automatically; resubmission is manual (single or bulk), only asynchronous faulted instances are recoverable, synchronous flows cannot be resubmitted, scheduled flows with schedule parameters are nonrecoverable, at most ten resubmissions apply per instance, a recovered instance may restart at its last wait/dehydration point, and discarded messages cannot be resubmitted. Source: [Resubmit Failed Messages](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/resubmit-failed-messages.html), retrieved 2026-12-24, *fetched-summary*
- `[tracing.levels]` Tracing levels are Production (activity stream kept 32 days; loop contents and invoke/logger inside loops are not logged), Audit (adds trigger and invoke payloads; 8 days) and Debug (all payloads and loop actions, up to 1000 iterations; 24 hours then reset to Production; marked not recommended). Source: [Activate an Integration](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/activate-integration.html), retrieved 2026-12-24, *fetched-summary* Caveat: Audit and Debug can expose sensitive payload data.
- `[actions.logger]` Logger writes static or variable-populated text to the activity stream and logs. Source: [Define Inbound Triggers, Outbound Invokes, and Actions](https://docs.oracle.com/en/cloud/paas/application-integration/integrations-user/define-inbound-triggers-outbound-invokes.html), retrieved 2026-12-24, *fetched-summary*
