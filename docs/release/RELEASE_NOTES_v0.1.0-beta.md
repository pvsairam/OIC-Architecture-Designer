# OIC Architecture Designer v0.1.0-beta (pre-release)

First beta of an open-source Agent Skill that turns business requirements into Oracle Integration (Gen3) architecture diagrams, implementation guides, test scenarios and a cited review. **Designs are proposals; nothing has been run in an Oracle Integration instance.**

## Highlights
- Natural-language requirement → completeness questions → architecture proposal (18 patterns) → diagram (offline HTML/SVG, SVG/PNG export) → implementation guide → test scenarios → cited review.
- Knowledge base of 127 entries paraphrased from primary Oracle documentation (read 2026-12-24), 20 declared gaps; documentation-verified vs archive-verified capability matrix.
- Documented limits enforced (5-min sync, 6-h scheduled, 5 parallel branches, FTP/stage-file limits, private endpoint / agent restrictions).
- Mapping verification against supplied schemas or samples; fault-handling, recovery and security recommendations marked *oracle-documented* or *design-heuristic*.
- Secondary mode: hardened `.iar` extraction and visualisation; unsupported constructs reported, never guessed.
- Mandatory JSON Schema validation (stdlib validator differential-tested against `jsonschema`), anonymiser and public-release scanner.

## Assets
| File | For |
|---|---|
| `oic-architecture-designer-v0.1.0-beta-claude-code.zip` | Claude Code (plugin marketplace) |
| `oic-architecture-designer-v0.1.0-beta-claude-ai.zip` | Claude.ai / Claude Desktop |
| `oic-architecture-designer-v0.1.0-beta-codex.zip` | Codex |
| `oic-architecture-designer-v0.1.0-beta-chatgpt.zip` | ChatGPT Skills |
| `oic-architecture-designer-v0.1.0-beta-source.zip` | sources |
| `SHA256SUMS`, `release-manifest.json` | verify downloads: `sha256sum -c SHA256SUMS` |
| `INSTALL.md`, `USAGE.md`, `TROUBLESHOOTING.md`, `LIMITATIONS.md`, `VALIDATION_REPORT.md`, `CHANGELOG.md`, `THIRD_PARTY_NOTICES.md`, `LICENSE` | documentation |

All packages are built from one canonical skill folder and are byte-identical apart from small wrapper files.

## Tested and untested
| | |
|---|---|
| ✅ Tested | Claude Code 2.1.332 on Windows 11 (plugin install, invocation, 8 real runs with fresh requirements); Python 3.14 on Windows (90 tests, 70 release checks, clean virtualenv, offline) |
| ✅ GitHub Actions passed | Linux and Windows × Python 3.10–3.14; macOS × Python 3.10 and 3.14 (best-effort job); package build, SHA-256 verification, reproducibility and clean-environment package tests; git-history scan |
| ❓ Untested | Claude.ai / Claude Desktop, Codex, ChatGPT Skills (OpenAI documents no upload format or script rules) |

## Known limitations
No `.iar` generation or deployment; only constructs seen in real archives can be extracted; knowledge gaps (FBDI/HDL layouts, ESS parameters, BI Publisher limits, scope-handler precedence, credential storage, mapper functions, release 27A); callback/child flows are described, not generated; an AI model, not a parser, turns prose into requirements. See `LIMITATIONS.md`.

## Feedback
Please report platform results with the *Platform test report* issue template, and never attach real archives or credentials.
