# OIC Architecture Designer

**An open-source Agent Skill that turns business requirements into Oracle Integration (Gen3) architecture diagrams, implementation guides, test scenarios and a cited review — and can document an existing `.iar` archive.**

[![CI](https://github.com/pvsairam/OIC-Architecture-Designer/actions/workflows/ci.yml/badge.svg)](https://github.com/pvsairam/OIC-Architecture-Designer/actions/workflows/ci.yml)

Status: **v0.1.0-beta** · Licence: MIT · Works as one canonical skill folder for **Claude**, **Claude Code**, **Codex** and **ChatGPT** (see [platform support](docs/PLATFORM_SUPPORT.md) — only Claude Code is tested so far) · Python 3.10+, standard library only, fully offline.

> ⚠️ **Beta.** Designs are *proposals*. They have never been built or run in an Oracle Integration instance, and the skill says so in every output. Oracle facts come only from a bundled, cited knowledge base; anything not found there is reported as **"not verified"**, never answered from memory. This project is independent and not affiliated with Oracle.

![A design generated from a plain-language requirement](docs/images/design-from-requirements.png)
*A paginated pull with per-record fault handling, generated from a business requirement and rendered offline in the skill's design system (HTML with embedded SVG; SVG and PNG export built in).*

## What it does
- **Understands requirements, then asks.** Turns your description into structured requirements and returns ranked clarification questions (blocking / important / advisory) instead of guessing.
- **Proposes an architecture** from 18 patterns (file → API, paginated pull, FBDI/HDL/ESS/BI Publisher, event relay, sync/async, routing, parallel fan-out, …) using documented adapters (REST, SOAP, FTP/SFTP, ERP/SCM, HCM, database).
- **Enforces documented limits** — 5-minute synchronous flows, 6-hour scheduled runs, 5 parallel branches, 1 GB FTP reads, stage-file limits, private-endpoint and connectivity-agent restrictions — as questions or review errors.
- **Writes the implementation guide** with build steps, connection prerequisites, mapping table, fault-handling/recovery/security recommendations (each marked *oracle-documented* with its source, or *design-heuristic*), functional test scenarios whose expected results say where they come from, and open items.
- **Verifies mappings** against schemas or samples you provide (XSD, sample JSON/XML, CSV header). Without metadata they stay **UNVERIFIED**.
- **Reviews the architecture** and states what was *and was not* checked — it never claims a design is defect-free.
- **Visualises existing integrations** (secondary mode): hardened in-memory `.iar` reader, no connection properties ever read, unsupported constructs reported instead of guessed.
- **Safe by design:** mandatory JSON Schema validation (fails closed), anonymiser and public-release scanner for sharing results.

![How the skill works](docs/images/skill-architecture.svg)

| Requirement → architecture | Routing (Switch) | Parallel fan-out |
|---|---|---|
| ![](docs/images/design-from-requirements.png) | ![](docs/images/routing-switch.png) | ![](docs/images/parallel-fanout.png) |

<details><summary>Gallery: 23 of the 24 generated scenarios across ERP, HCM and SCM</summary>

![ERP scenarios](docs/images/scenarios-erp.png)
![HCM scenarios](docs/images/scenarios-hcm.png)
![SCM scenarios](docs/images/scenarios-scm.png)
</details>

<details><summary>Secondary mode: an existing integration, anonymised</summary>

![IAR visualisation](docs/images/iar-visualisation.png)
</details>

## Platform support
| Platform | Status |
|---|---|
| Claude Code 2.1.332 (Windows 11) | ✅ **Tested** (plugin install, invocation, 8 real runs) |
| Python 3.14, Windows 11 | ✅ **Tested** locally (90 tests, 70 release checks, clean virtualenv, offline) |
| Linux and Windows × Python 3.10–3.14 | ✅ **GitHub Actions passed** (selftest + 90 tests; run #2) |
| macOS × Python 3.10 and 3.14 | ✅ **GitHub Actions passed** (run #2); macOS is now a best-effort CI job because GitHub's macOS runners queue for long periods |
| Claude.ai / Claude Desktop | ❓ **Untested** (format verified) |
| Codex | ❓ **Untested** (format verified) |
| ChatGPT Skills | ❓ **Untested, unverified** (OpenAI publishes no upload format or script rules) |

Details and evidence: [docs/PLATFORM_SUPPORT.md](docs/PLATFORM_SUPPORT.md) · full report: [docs/VALIDATION_REPORT.md](docs/VALIDATION_REPORT.md).

## Install
Download a package from the [Releases](https://github.com/pvsairam/OIC-Architecture-Designer/releases) page and verify it against `SHA256SUMS`.

| Platform | Package | Steps (short) |
|---|---|---|
| Claude Code | `…-claude-code.zip` | unzip → `claude plugin marketplace add <folder>` → `claude plugin install oic-architecture-designer@oic-architecture-designer-local` (or copy the skill folder to `~/.claude/skills/`) |
| Claude.ai / Desktop | `…-claude-ai.zip` | Plugins → Add → Upload plugin; code execution must be enabled |
| Codex | `…-codex.zip` | unzip into `$HOME` (user) or a repository root → restart Codex → `$oic-architecture-designer` |
| ChatGPT | `…-chatgpt.zip` | Skills → Upload from your computer (eligible workspaces) — untested |

Full instructions: [docs/INSTALL.md](docs/INSTALL.md). Check any install with `python <skill-folder>/scripts/selftest.py --no-network` (expected: `selftest: ALL PASSED`).

## Use
Describe an integration in your own words, for example:

> *"Every night we receive an order CSV (about 3 MB) on a partner SFTP server. Create each order in our order-management REST API. If a row fails, keep going and email support. Orders must not be created twice."*

The skill writes `requirements.json`, asks what is missing, then produces `workflow.json`, `diagram.html`, `guide.md`, `review.json` and `test-scenarios.json` (or stops with questions). The same steps from the command line:

```bash
python oic-architecture-designer/scripts/oic_design.py check requirements.json
python oic-architecture-designer/scripts/oic_pipeline.py requirements requirements.json -o oic-out/
python oic-architecture-designer/scripts/oic_pipeline.py iar MyIntegration.iar -o oic-out/ --anonymize   # secondary mode
python oic-architecture-designer/scripts/kb_query.py --id adapter.ftp.size                              # cited documentation lookup
```
More: [docs/USAGE.md](docs/USAGE.md) · [sample outputs](docs/example-output/) · [troubleshooting](docs/TROUBLESHOOTING.md).

## Documentation
| | |
|---|---|
| What is verified, what is not | [limitations](oic-architecture-designer/references/limitations.md) · [capability matrix](oic-architecture-designer/references/capability-matrix.md) |
| Knowledge base and research log | [kb](oic-architecture-designer/references/kb/) · [maintenance](oic-architecture-designer/references/kb-maintenance.md) · [research log](docs/phase5-report.md) |
| Visual design system | [design contract](oic-architecture-designer/references/design-contract.md) |
| Release | [release notes](CHANGELOG.md) · [validation report](docs/VALIDATION_REPORT.md) · [publishing checklist](docs/release/PUBLISH_CHECKLIST.md) |

## Quality
90 unit/integration tests (incl. a 22,781-mutation differential test of the schema validator against the reference `jsonschema`), 29 end-to-end requirement scenarios (24 designed across ERP/HCM/SCM + 5 deliberately blocked) with cross-artefact consistency checks, 70 release-package checks in clean environments, and 8 real Claude Code runs with fresh requirements. GitHub Actions run the test suite on Linux and Windows (Python 3.10–3.14) and macOS (3.10, 3.14, best effort), build and verify the release packages and SHA-256 checksums, check that the build is reproducible, and scan the git history.

## Privacy
Nothing leaves your machine: no network calls, no telemetry. `.iar` files are read in memory with size, ratio and path checks; connection properties (credentials, wallets) are never read. Customer material belongs in a git-ignored `private/` folder; use `anonymize_model.py` before sharing a model and `check_public_release.py` before distributing.

## Repository layout
```
oic-architecture-designer/   the canonical skill (SKILL.md, scripts, references, schemas, assets, tests)
packaging/                   per-platform wrapper files (no code) and the design lock
tools/                       release builder, package tests, git-history scanner
docs/                        install, usage, platform support, reports, examples, images
.github/                     CI, manual release workflow, issue/PR templates
```
Develop: `python -m unittest discover -s oic-architecture-designer/tests` · build packages: `python tools/build_release.py` · test them: `python tools/test_release.py`.

## Contributing, security, licence
See [CONTRIBUTING.md](CONTRIBUTING.md) and [SECURITY.md](SECURITY.md). Licence: **MIT** ([LICENSE](LICENSE)); third-party material (Inter font under the SIL OFL; cited, not redistributed, Oracle documentation) in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Oracle, Oracle Integration and Oracle Fusion are trademarks of Oracle and/or its affiliates.
