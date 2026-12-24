# Release notes

## v0.1.0-beta (2026-12-24)
First public beta (not yet published). One canonical skill, packaged for Claude, Claude Code, ChatGPT and Codex.

### What it does
- Natural-language requirement → structured requirements → completeness questions → architecture proposal (18 patterns) → diagram (HTML/SVG/PNG, approved visual design) → implementation guide → functional test scenarios → cited review.
- Mapping verification against supplied schemas/samples; recommendations for faults, recovery, security, performance.
- Knowledge base of 127 entries read from primary Oracle documentation (2026-12-24) with 20 declared gaps; capability matrix separating documentation-verified from archive-verified.
- Secondary mode: hardened `.iar` extraction and visualisation (fault names and map targets resolved from the archive); unsupported constructs reported, never guessed.
- Mandatory JSON Schema validation everywhere (stdlib validator, differentially tested against `jsonschema`).
- Release safeguards: anonymiser, hashed denylist, public-release scanner.

### Known limitations (see `references/limitations.md`)
No generation of `.iar`, no deployment, no execution against Oracle; only constructs seen in archives are extractable; knowledge gaps (FBDI/HDL layouts, ESS parameters, BI Publisher limits, scope-handler precedence, credential storage, mapper functions, release 27A); Claude.ai, Codex and ChatGPT installs are untested by the maintainers. CI: Linux and Windows (Python 3.10–3.14) and macOS (3.10, 3.14) passed on GitHub Actions.

### Verification summary
See `docs/VALIDATION_REPORT.md`.
