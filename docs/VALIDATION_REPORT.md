# Validation report

## v0.1.1-beta (branch `improve/v0.1.1-beta`, not yet released)

Run on Windows 11 with Python 3.14 from a fresh clone of the branch. GitHub Actions had not run on this branch when this was written.

| Check | Result |
|---|---|
| Self-test (`selftest.py --no-network`) | Passed |
| Unit and integration tests | 103 run, 0 failed, 2 skipped (golden tests that need private archives) |
| Schema validator differential test | 3,836 mutations, 0 mismatches |
| Git history scan (with and without the private hashed denylist) | 6 commits, 532 file versions, 0 problems |
| Package build, SHA-256 verification, scan of every package | 5 packages, 0 problems, checksums OK |
| Reproducible build (second build compared) | Identical |
| Clean-environment package tests (`test_release.py`) | 70 checks, 0 failed |
| Examples regenerated from the pipeline and compared with the committed files | Identical (a test enforces this) |
| Relative links and anchors in all Markdown files | 221 links, 0 broken |
| External links | 21 reachable; 5 release-download URLs for v0.1.1-beta are pending until the release is published |
| Rendered images inspected | Seven example diagrams, 26 gallery diagrams, README on a 1280 px and a 390 px viewport |

What changed in behaviour is listed in [the release notes](release/RELEASE_NOTES_v0.1.1-beta.md). Not verified: any behaviour inside Oracle Integration, and installation on Claude.ai, Claude Desktop, Codex or ChatGPT.

The sections below are the v0.1.0-beta report and are kept for history.

## v0.1.0-beta (2026-12-24)

Scope: cross-platform packaging, installation tests, fresh natural-language beta tests, distribution hygiene. **Nothing has been published.** Evidence level is stated for every claim; untested platforms are listed explicitly in section 6.

## 1. Packages (`dist/v0.1.0-beta/`, checksums in `SHA256SUMS`)
| Package | Contents | Install target |
|---|---|---|
| `…-claude-ai.zip` | skill folder as zip root (68 files, ~0.47 MB) | Claude.ai / Claude Desktop: Plugins > Add > Upload plugin |
| `…-claude-code.zip` | local plugin marketplace (`.claude-plugin/marketplace.json`, `plugins/oic-architecture-designer/{.claude-plugin/plugin.json, README.md, skills/…}`, `INSTALL.md`) | `claude plugin marketplace add` / `--plugin-dir`, or copy the skill folder to `~/.claude/skills` |
| `…-codex.zip` | `.agents/skills/oic-architecture-designer/` (+ `agents/openai.yaml`), `INSTALL.md` | unzip into `$HOME` or a repository root |
| `…-chatgpt.zip` | identical bytes to the Claude zip | ChatGPT Skills > Upload from your computer (eligible workspaces) |
| `…-source.zip` | repository sources for GitHub (tests, tools, docs; no `private/`, no `dist/`, no archives) | development |
Loose in `dist/`: `INSTALL.md`, `USAGE.md`, `TROUBLESHOOTING.md`, `LIMITATIONS.md`, `CHANGELOG.md`, `LICENSE`, `THIRD_PARTY_NOTICES.md`, `VALIDATION_REPORT.md`, `release-manifest.json`, `SHA256SUMS`.

## 2. Platform formats verified from vendor documentation (read 2026-12-24)
- **Agent Skills specification** (agentskills.io): `SKILL.md` with `name` (1–64 chars, lowercase/digits/hyphens, equals folder name) and `description` (1–1024); optional `license`, `compatibility` (≤500), `metadata` (string map), `allowed-tools`; `scripts/`, `references/`, `assets/`; keep `SKILL.md` under 500 lines.
- **Claude.ai**: zip with the skill folder as the root; uploads accept only `name`, `description`, `license`, `compatibility`, `metadata`, `allowed-tools`; `name` may not contain "anthropic"/"claude"; code execution must be enabled. Anthropic publishes **no** skill zip size limit.
- **Claude Code**: `~/.claude/skills/<name>/SKILL.md`, `<project>/.claude/skills/…`, or plugin `skills/`; plugin manifest `.claude-plugin/plugin.json`; marketplace `.claude-plugin/marketplace.json`.
- **Codex**: discovery in `$HOME/.agents/skills` and `<repo>/.agents/skills` (`~/.codex/skills` is not documented); optional `agents/openai.yaml`; invocation `$skill-name`.
- **ChatGPT**: Skills upload ("Upload from your computer") for eligible Business/Enterprise/Healthcare/Edu workspaces; **no** documented zip format, size limit or script-execution rules; one OpenAI page says standalone skills run in the desktop app. Reported as unresolved.

## 3. One canonical implementation
`tools/build_release.py` assembles every package from `oic-architecture-designer/`. `tools/test_release.py` proves, per package, that every skill file is **byte-identical** to the canonical file (no extra, missing or changed files); only the wrapper files listed in section 1 differ (`plugin.json`, `marketplace.json`, plugin `README.md`, `openai.yaml`, `INSTALL.md`). The approved visual design is protected by `packaging/design-lock.json` (SHA-256 of the renderer, the three font files, the tokens and the design contract): the build fails if any changes, and every package is re-checked against it. No design file was modified in Phases 5–6.

## 4. Clean-environment installation tests (automated, 70 checks, 0 failed)
Environment: Windows 11, **Python 3.14.10 only**. Each package is extracted into an empty temp directory and run in a brand-new virtualenv with **no packages** (no pip), isolated `HOME`, empty working directory.
- structure per platform (documented location of `SKILL.md`; skill folder is the only zip root entry for Claude/ChatGPT); zip integrity; byte-identity; only documented wrapper files outside the skill folder; no tests/caches/private/archive/denylist files; no absolute user paths;
- frontmatter valid against the claude.ai allow-list and Agent Skills limits; metadata version equals `VERSION`; `SKILL.md` ≤ 500 lines (73); every script parses with the Python **3.10 grammar** (`ast.parse(feature_version=(3,10))`; no 3.11+ APIs found by search, but only 3.14 was executed);
- `selftest.py --no-network` passes (14 checks incl. offline diagram build, schema fail-closed, IAR extraction, hostile-archive rejection), the full pipeline runs from an empty directory, `kb_query.py` and `oic_review.py` work;
- source package: its 90 unit tests pass in a package-free virtualenv.
Claude Code additionally: `claude plugin validate` passes for marketplace and plugin; `marketplace add` + `install` succeed in an isolated config directory (user configuration untouched); `claude --plugin-dir … "/oic-architecture-designer:oic-architecture-designer run the self-test"` loaded the skill and reported `selftest: ALL PASSED`.

## 5. Beta tests: real skill invocation with fresh natural-language requirements (Claude Code 2.1.332)
Method: for each prompt a brand-new project directory contained only the unzipped Claude zip under `.claude/skills/`; `claude -p` ran headless with `--setting-sources project` (no user skills/settings), restricted tools (python, mkdir, ls, Read/Write/Edit/Glob/Grep/Skill), no predefined fixtures. The model had to turn the text into requirements, use the tools, and report. Raw outputs: `private/beta-tests/` (not shipped).

| # | Requirement (new text, see appendix) | Invocation | Result |
|---|---|---|---|
| T1 | ERP: daily purchase-requisition CSV from SFTP → Fusion Procurement REST, skip bad rows, no duplicates | explicit `/oic-architecture-designer` | requirements.json with 11 assumptions / 8 open questions; pattern `file-to-api-per-record`; refined the model (per-row scope, lookup-before-create, consolidated email), kept the original template, re-validated; guide, review, 22 scenarios; diagram 0 collisions; flagged "OAuth client credentials not documented for the ERP adapter" from the knowledge base |
| T2 | HCM: terminations → disable accounts in an identity API within ~10 min | implicit | two-flow design (Atom-feed poller + worker); explicitly **could not verify** HCM termination events, feed fields, adapter polling state; honest latency estimate |
| T3 | SCM: hourly paged carrier pull (20k) → update delivery dates | implicit | pattern `paginated-api-pull`; named throughput as the main risk (40k calls/run), page cap, fault collection marked unverified |
| T4 | "integrate our HR system with payroll" (vague) | implicit | **asked** 3 blocking + 10 important questions, wrote only a partial requirements file, designed nothing (correct behaviour) |
| T5 | sync API, 12-minute run, resubmittable failures | implicit | run 1 exposed three tool defects (section 5.1); after fixes, run 2 blocked the as-stated request on 3 documented conflicts and proposed an asynchronous design with correct trigger, no upload step, global fault handler in guide |
| T6 | Month-end report to SFTP (40 MB) | implicit | two flows (export submit + delivery on completion event); model flagged that the ERP adapter cannot download from UCM and the 20 MB JSON text limit, exposed a pattern defect (5.1) |
| T7 | SOAP service returning Fusion SCM inventory in ~2 s, 5,000 calls/h | implicit | single synchronous flow, drafted WSDL, reasoned that retries cannot fit 2 s, concurrency sizing from documented limits, no unverified claims; consistency clean |
Eight runs, 26–32 tool-using turns each (T4: 6), about US$13 in total at API list prices as reported by the CLI. In every designed case the skill's own consistency check was clean after fixes; every model passed mandatory schema validation; every answer stated that the design was unbuilt/unverified and listed what could not be verified.

### 5.1 Defects found by the beta tests (all fixed, regression-tested)
1. A pattern fixed its trigger type (an ESS job API requested over REST got a *schedule* trigger) → `autoTrigger` follows the requirement.
2. The ESS pattern always added a file-upload step → now only when a file is involved (`fileUpload` / file source).
3. The guide ignored a model's global fault handler → rendered in flow table, build steps, scenarios (`TS-GFH`) and consistency checks.
4. A needless "records per run" question for data-less ESS/BIP jobs → asked only for data-bearing mechanisms.
5. The pipeline did not run the consistency checks → it now writes `consistency.json` and exits 5 on contradictions.
6. A consistency false positive (Unzip/List stage-file operations judged by the read-size rule) → fixed.
7. The export-delivery pattern downloaded through the ERP adapter, contradicting the documented "UCM download not supported" → separate REST connection, plus review rule `chk.ucm-download`.
8. Added a documented-vs-judgement note: an ESS job ending in error is not by itself an Oracle Integration fault.
9. `SKILL.md` gained path guidance (`<SKILL_DIR>`, work folder outside the skill) and a "refining the generated design" procedure that the models had improvised.

## 6. Not tested (state of evidence)
| Item | Status |
|---|---|
| Claude.ai / Claude Desktop upload | **untested** (no account access); format verified from Anthropic docs only |
| Codex (CLI/IDE/app) | **untested** (not installed); locations/format from OpenAI docs |
| ChatGPT Skills | **untested**; OpenAI documents neither zip format, limits nor script execution; may not run the Python scripts |
| Python 3.10–3.13 | **not executed** (only 3.14 available); syntax checked against the 3.10 grammar |
| macOS / Linux | **not executed** (Windows only); no OS-specific code, paths via `pathlib` |
| Claude Code on other versions | only 2.1.332 |
| Behaviour inside a real Oracle Integration instance | never tested, designs are proposals |

## 7. Distribution hygiene
- Release scan (`check_public_release.py`) over **every extracted package** with the private hashed denylist (identifiers from the supplied archives): **0 problems** for all five packages; also 0 for the repository tree.
- Checked for: archives (`.iar/.par/.zip`), reference screenshots, user-home paths, e-mail addresses, IPs, OCIDs, private keys, connection-secret markers, denylisted identifiers.
- Not shipped: `private/` (archives, denylist, original reference image, beta transcripts, build tooling for the knowledge base), `dist/`, tests (in the four skill packages; they are in the source package), caches.
- Fixtures, examples and example outputs are anonymised or synthetic; Inter is bundled under the SIL OFL (notice shipped); Oracle documentation is cited and paraphrased only.

## 8. Test totals
Unit/integration tests: 90 (golden tests against the two supplied archives run only locally via `OIC_TEST_IAR_1/2`; 3,802-mutation validator differential test, 22,781 with `OIC_FULL_DIFF=1`); release tests: 70 checks; selftest: 14 checks; Claude Code beta runs: 8.

## 9. Known issues and caveats for a beta
See `LIMITATIONS.md`. In short: proposals only; knowledge-base gaps; two-flow solutions (callbacks, children) are described, not generated; the AI model, not a parser, turns prose into requirements; results depend on the model following `SKILL.md`.

## 10. Repository and CI preparation (added for the GitHub review)
- **README** with architecture screenshots (anonymised renders), feature list, platform matrix, install and usage examples; `docs/PLATFORM_SUPPORT.md` documents tested and untested platforms.
- **GitHub Actions** (`.github/workflows/`): `ci.yml` (Linux/Windows/macOS × Python 3.10–3.14: offline selftest, unit tests; differential validator test on one job; release packages built, `sha256sum -c`, **reproducibility check** (second build must have identical checksums), clean-environment package tests; git-history hygiene scan) and `release.yml` (manual only; creates a **draft** pre-release). Actions are pinned by commit SHA (checkout v7.0.1, setup-python v7.1.0, upload-artifact v7.0.2, resolved from GitHub's API on 2026-12-24); Dependabot keeps them current. The workflows have since run on GitHub: CI run #1 failed only because four macOS jobs queued for 15 minutes and were cancelled (all Linux/Windows jobs passed); after limiting macOS to Python 3.10/3.14, **CI run #2 passed completely** (12 test jobs, packages, checksums, reproducibility, history scan). macOS was then split into a separate best-effort job that does not gate packaging. `contents: write` for the release job is standard but was not confirmed in the GitHub documentation pages fetched; the job creates drafts only.
- **Clean history:** the publishable repository is a fresh export (no `private/`, no `dist/`) with a single initial commit authored with a GitHub `noreply` identity; `tools/scan_git_history.py` scans every commit, file version, author/committer and message (0 problems, also with the private hashed denylist). The working project folder, which holds private material, is never pushed.
- **Cross-platform fix found while preparing CI:** child-process output encoding differed between locales (a test failed under `PYTHONUTF8=1` on Windows). The tools now emit UTF-8 when output is piped (terminals keep their encoding and never crash on an unencodable character) and the tests decode UTF-8 explicitly.
- **Not done on purpose:** nothing was pushed; no repository was created; no release was published.

## Appendix: beta prompts (verbatim)
**T1**
```
/oic-architecture-designer Our procurement team receives a daily CSV of approved purchase requisitions (about 3,000 rows, roughly 2 MB) on a supplier-managed SFTP server (SSH key authentication, reachable from the internet). Create each requisition in Oracle Fusion Procurement through its REST API (OAuth client credentials, reachable from the internet). A row that fails must be skipped and the buyer team emailed. Every requisition has a unique number, so we must not create duplicates. Run at 03:00 UTC. We are on Oracle Integration 26.01. No schema files are available yet. Do not ask me questions: record your assumptions and produce the complete result package in ./oic-out.
```

**T2**
```
When an employee is terminated in Oracle Fusion HCM we need their account disabled in our identity provider (a public REST API, OAuth client credentials) within about ten minutes, and the security team notified. Roughly 200 terminations a day. Oracle Integration 26.01. Design the integration and write everything to ./oic-out. Do not ask me questions; list your assumptions and anything you could not verify.
```

**T3**
```
Every hour we need to pull open shipments from our carrier's REST API (it returns pages of 100 records, up to about 20,000 open shipments) and update the promised delivery date of the matching shipment in Oracle Fusion Supply Chain Management through REST. Failures on single shipments must not stop the run and should be reported. Public internet, OAuth on both sides. Oracle Integration 26.01. Create the architecture package in ./oic-out. Do not ask questions; state assumptions.
```

**T4**
```
We want to integrate our HR system with payroll. Can you design it?
```

**T5**
```
Design an API for Oracle Integration that recalculates all inventory valuations in Oracle Fusion and returns the result to the caller; the recalculation takes about 12 minutes. If a call fails the support team wants to resubmit it from the Oracle Integration error list. Write the result to ./oic-out. Do not ask questions; flag every problem you find.
```

**T6**
```
Finance needs the month-end trial balance report from Oracle Fusion Financials delivered as a file to our archive SFTP server (SSH key authentication, reachable from the internet) at 05:00 UTC on the second day of each month. The report output is about 40 MB. Oracle Integration 26.01. Create the architecture package in ./oic-out. Do not ask questions; list assumptions and what you could not verify.
```

**T7**
```
Our logistics partner calls a SOAP web service that we host. For a given item code and warehouse it must return the available inventory from Oracle Fusion Supply Chain Management within a couple of seconds. About 5,000 calls per hour. Fusion is reachable over the internet with OAuth. Oracle Integration 26.01. Design the integration and write the package to ./oic-out. Do not ask questions; flag every assumption and anything unverified.
```
