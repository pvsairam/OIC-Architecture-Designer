# Platform support

Version 0.1.1-beta. "Tested" means the maintainers ran it. "Format verified" means the package follows the vendor's published rules but has never been installed there. Do not assume anything marked "not tested" works.

| Platform | Package | Status | Evidence |
|---|---|---|---|
| Claude Code 2.1.332, Windows 11 | plugin marketplace zip, or skill folder | Tested | `claude plugin validate`, install into an isolated configuration, invocation of `/oic-architecture-designer:oic-architecture-designer`, and 8 headless runs with fresh requirements (v0.1.0-beta) |
| Python 3.14, Windows 11 | all | Tested | Unit tests, release checks in a clean virtual environment with no packages and no network, self-test |
| Linux and Windows, Python 3.10 to 3.14 | all | Tested in GitHub Actions | Self-test and the unit tests on all ten combinations; package build, checksum, reproducibility and clean-environment checks; git history scan |
| macOS, Python 3.10 and 3.14 | all | Tested in GitHub Actions, best effort | Passed on the v0.1.0-beta CI run. macOS runs as a separate job because GitHub's macOS runners sometimes queue for a long time. In one run four jobs were cancelled while queued and none failed. Python 3.11 to 3.13 are not run on macOS |
| Claude.ai and Claude Desktop | `claude-ai.zip` | Not tested, format verified | The build enforces Anthropic's published zip layout and frontmatter fields. Nobody has uploaded it to claude.ai |
| Codex (CLI, IDE, app) | `codex.zip` | Not tested, format verified | Discovery paths and `agents/openai.yaml` keys come from OpenAI documentation. Codex was not installed during packaging |
| ChatGPT Skills | `chatgpt.zip` | Not tested, unverified | OpenAI documents the upload path and eligible workspaces only. It documents no zip format, size limit or script rules |

Results for the v0.1.1-beta changes: the unit tests and package checks were run locally on Windows with Python 3.14. The branch had not been through GitHub Actions when this was written.

Please report results from untested platforms with the "Platform test report" issue template.
