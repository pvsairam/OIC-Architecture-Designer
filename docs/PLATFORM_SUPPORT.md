# Platform support (v0.1.0-beta)

"Tested" means the maintainers ran it; "format verified" means the package follows the vendor's published rules but was never installed there. Nothing marked "untested" should be assumed to work.

| Platform | Package | Status | Evidence |
|---|---|---|---|
| **Claude Code 2.1.332**, Windows 11 | plugin marketplace zip; skill folder | **Tested** | `claude plugin validate` (marketplace and plugin), isolated install, `/oic-architecture-designer:oic-architecture-designer` invocation, discovery of the project skill, 8 headless runs with fresh natural-language requirements (explicit `/skill` and implicit triggering) |
| Python **3.14.10**, Windows 11 | all | **Tested** | 90 unit/integration tests, 70 release checks (clean virtualenv, no packages, no network), selftest |
| Python 3.10, 3.11, 3.12, 3.13 | all | **Syntax verified only** (3.10 grammar via `ast`) | CI matrix is defined (`.github/workflows/ci.yml`) but has **not run yet** |
| Linux, macOS | all | **Untested** | no OS-specific code; CI matrix defined, not yet run |
| **Claude.ai / Claude Desktop** | `…-claude-ai.zip` | **Untested**, format verified | Anthropic's published zip layout and frontmatter allow-list are enforced by the build; no account access during packaging; Anthropic publishes no skill zip size limit |
| **Codex** (CLI/IDE/app) | `…-codex.zip` | **Untested**, format verified | Discovery paths and `agents/openai.yaml` keys taken from OpenAI documentation; Codex not installed during packaging |
| **ChatGPT** Skills | `…-chatgpt.zip` | **Untested, unverified** | OpenAI documents the upload path and eligible workspaces only; it documents no zip format, size limit or script-execution rules, and one OpenAI page says standalone skills run in the ChatGPT desktop app |

Please report results from untested platforms through the *Platform test report* issue template.
