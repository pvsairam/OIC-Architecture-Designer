# OIC Architecture Designer

## What is OIC Architecture Designer?

OIC Architecture Designer is an open-source Agent Skill for Oracle Integration (Gen3). You describe an integration in plain language. The skill asks what is missing, proposes an architecture, and produces:

- a diagram (one offline HTML file with embedded SVG, plus SVG and PNG export)
- an implementation guide with build steps, mappings, fault handling and security notes
- functional test scenarios
- a review that cites Oracle documentation and says what it did not check

It can also read an existing `.iar` archive and draw and document it. That is the secondary mode.

The skill is one folder (`oic-architecture-designer/`) that follows the Agent Skills format. The same folder is packaged for Claude, Claude Code, Codex and ChatGPT. Only Claude Code has been tested end to end. See [Supported platforms](#supported-platforms).

Version 0.1.1-beta. This is a beta. Every design is a proposal. No design has been built or run in an Oracle Integration instance, and the skill says so in its output. Oracle facts come from a bundled knowledge base of paraphrased documentation with source links. Anything not found there is reported as "not verified". This project is independent and is not affiliated with Oracle.

## Architecture preview

[![Invoice pull: a paged pull from a source system with a fault scope around each record](docs/gallery/erp-08-invoice-pull-paginated.png)](docs/gallery/erp-08-invoice-pull-paginated.png)

*A scheduled pull that reads pages from a source API. The scope with the fault handler sits inside the For each loop, so a failed record is logged and the loop continues with the next record. The skill generated this diagram from a test requirement. The integration is illustrative. On a small screen, tap the image to open it at full size.*

More diagrams: [five worked examples](docs/examples/README.md) and the [gallery](docs/gallery.md) of every generated scenario.

## Features

- Turns a requirement into structured questions, ranked as blocking, important or advisory. It does not guess.
- Chooses from 18 patterns (file to API, paged pull, FBDI, HDL, ESS, BI Publisher, event relay, sync and async, routing, parallel fan-out and others) and from the documented adapters.
- Enforces documented limits, such as the 5 minute synchronous limit, 6 hour scheduled runs, 5 parallel branches and the 1 GB FTP read limit. A broken limit becomes a question or a review error.
- Writes an implementation guide. Each recommendation is marked `oracle-documented` with a source, or `design-heuristic`.
- Checks mappings against schemas or samples that you supply. Without them, mappings stay `UNVERIFIED`.
- Reports what the requirements ask for but the diagram does not contain (notification, duplicate prevention, recovery, retry) as incomplete implementation items.
- Cross-checks its own output. `consistency.json` lists contradictions between the requirements, model, guide, scenarios and review. The pipeline exits with code 5 if it finds any.
- Validates every model against a JSON Schema and fails closed.
- Reads `.iar` files in memory with size, ratio and path checks. Connection properties are never read, and unsupported constructs are reported, not guessed.

![How the skill works](docs/images/skill-architecture.svg)

## Prerequisites

- Python 3.10 or newer on the machine where the skill's scripts run. The scripts use only the standard library.
- One of the supported assistants: Claude Code, Claude.ai or Claude Desktop with code execution enabled, Codex, or ChatGPT Skills (eligible workspaces).
- A modern browser to open the diagram.

## Installation

Download the package for your platform from the [releases page](https://github.com/pvsairam/OIC-Architecture-Designer/releases), then follow [docs/INSTALL.md](docs/INSTALL.md). It has copyable Windows PowerShell and macOS or Linux commands for each platform, checksum verification, update and uninstall steps.

Quick check after any install (use `python3` where `python` is not Python 3):

```bash
python <skill-folder>/scripts/selftest.py --no-network
```

The last line should read `selftest: ALL PASSED`.

## Getting started

1. Install the skill for your platform.
2. Describe an integration. For example:

   > Every night we receive an order CSV (about 3 MB) on a partner SFTP server. Create each order in our order-management REST API. If a row fails, keep going and email support. Orders must not be created twice.

3. Answer the questions the skill asks.
4. Open `diagram.html` from the output folder in a browser. Read `guide.md`.

Where the files are saved depends on the platform. In Claude Code and Codex they go to a folder in your working directory (`oic-out/` by default). In Claude.ai and ChatGPT they are attached to the chat for download. See [docs/USAGE.md](docs/USAGE.md).

## Usage examples

The same steps work from the command line:

```bash
python oic-architecture-designer/scripts/oic_design.py check requirements.json
python oic-architecture-designer/scripts/oic_pipeline.py requirements requirements.json -o oic-out/
python oic-architecture-designer/scripts/oic_pipeline.py iar MyIntegration.iar -o oic-out/ --anonymize
python oic-architecture-designer/scripts/kb_query.py --id adapter.ftp.size
```

Five complete, reproducible examples, each with its requirements file, commands, diagram, guide, test scenarios and limitations:

| Example | Pattern |
|---|---|
| [01 Supplier creation](docs/examples/01-supplier-creation-rest/README.md) | Synchronous REST to Oracle ERP Cloud |
| [02 AP invoice import](docs/examples/02-ap-invoice-import-fbdi/README.md) | SFTP file to ERP Cloud with FBDI |
| [03 Employee import](docs/examples/03-employee-import-hdl/README.md) | SFTP file to HCM Cloud with HDL |
| [04 Report to SFTP](docs/examples/04-bi-publisher-report-to-sftp/README.md) | BI Publisher report, delivered to SFTP |
| [05 Employee routing](docs/examples/05-employee-routing-switch/README.md) | Switch by country |

Two more show safe handling: [incomplete requirements](docs/examples/06-incomplete-requirements/README.md) and an [unsupported pattern](docs/examples/07-unsupported-pattern/README.md).

## Expected outputs

For a requirement that is complete enough to design, the pipeline writes these files to the output folder:

| File | Content |
|---|---|
| `workflow.json` | The validated model that everything else is generated from |
| `diagram.html` | The diagram (open in a browser; SVG and PNG buttons export it) |
| `guide.md` | The implementation guide |
| `test-scenarios.json` | Functional test scenarios |
| `review.json` | Findings and recommendations |
| `consistency.json` | Contradictions found between the artifacts. Empty means none were found by these checks, not that the design is right |
| `design-report.json`, `questions.json` | Why the pattern was chosen and which questions are still open |

Exit codes: 0 done, 1 error, 2 schema validation failed, 3 blocked by questions or no matching pattern, 4 done but archive extraction incomplete, 5 consistency problems found.

## Supported platforms

| Platform | Status |
|---|---|
| Claude Code 2.1.332 on Windows 11 | Tested: plugin install, invocation and 8 runs with fresh requirements |
| Python 3.10 to 3.14 on Linux and Windows | Tested in GitHub Actions |
| Python 3.10 and 3.14 on macOS | Tested in GitHub Actions (best-effort job) |
| Claude.ai and Claude Desktop | Not tested. The package follows Anthropic's published format |
| Codex | Not tested. The package follows OpenAI's published layout |
| ChatGPT Skills | Not tested. OpenAI documents no zip format or script rules |

Details and evidence: [docs/PLATFORM_SUPPORT.md](docs/PLATFORM_SUPPORT.md).

## Known limitations

- No design has been run in Oracle Integration. Treat every output as a proposal to review.
- The skill does not know your tenancy, release or limits. It checks the limits it has documented.
- Eighteen patterns are covered. A requirement that matches none gets questions, not a design.
- The knowledge base declares 20 gaps. They are listed in [limitations](oic-architecture-designer/references/limitations.md) and are never filled from memory.
- Mapping checks only compare the samples or schemas you supply. They do not prove a mapping works in Oracle Integration.
- Archive extraction supports single-integration archives. Unknown constructs are drawn as unknown and the run is marked incomplete.
- Local scripts work offline, but your assistant may not. See [Privacy](SECURITY.md#privacy).

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Report vulnerabilities as described in [SECURITY.md](SECURITY.md). Run the tests with `python -m unittest discover -s oic-architecture-designer/tests`.

## License

MIT. See [LICENSE](LICENSE). Third-party notices (the Inter font under the SIL Open Font License) are in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Oracle, Oracle Integration and Oracle Fusion are trademarks of Oracle and its affiliates.
