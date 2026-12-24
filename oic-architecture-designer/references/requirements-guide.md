# Requirements guide

`schemas/requirements.schema.json` is the contract. Principles: capture what the user said; leave the rest out (`unknown`); never guess.

| Field | Ask about | Why it matters (KB id) |
|---|---|---|
| `trigger.type` | REST call, schedule, file arrival, event | style, recovery (`errors.resubmit`) |
| `trigger.frequency` | cadence and time zone for schedules | scheduled integrations need a schedule |
| `responseMode` | synchronous vs asynchronous | only async faulted instances are resubmittable |
| `sources[]/targets[]` `.kind` | REST API, SOAP, SFTP/FTP, Oracle ERP Cloud, database, other | adapter selection (`adapter-selection.json`) |
| `.metadata` | XSD/WSDL/OpenAPI, sample JSON/XML, CSV header | mappings can only be verified against real metadata |
| `.auth`, `.reachable` | auth style; public vs private | security policies; private-endpoint restrictions |
| `processing.iteration` | per record vs batch | For each vs single call |
| `volume.*` | records/run, max file MB, payload KB | Stage File 10 MB guidance, FTP 1 GB polling, REST 413 |
| `errorHandling.*` | per-record failure policy, recovery, notification | fault handlers; conflicts with documented recovery rules |
| `security.dataClassification` | public … restricted | tracing level (Audit/Debug expose payloads) |
| `oicVersion` | target release | some KB facts are version-specific |

Priorities returned by the checker: **blocking** (no trustworthy design without it), **important** (design proceeds with stated assumptions), **advisory**.
