# Installation (v0.1.0-beta)

One canonical skill folder, `oic-architecture-designer/`, is packaged unchanged for every platform; only small wrapper files differ. Requirements: **Python 3.10 or newer** on the machine where the skill's scripts run (standard library only — no packages, no network). Platform facts below come from the vendors' documentation (read 2026-12-24); anything not testable here is marked **untested**.

After installing anywhere, check it works:

```
python <skill-folder>/scripts/selftest.py --no-network
```
Expected last line: `selftest: ALL PASSED` (use `python3` where `python` is not Python 3).

## Claude (claude.ai / Claude Desktop)
Package: `oic-architecture-designer-v0.1.0-beta-claude-ai.zip` (the skill folder is the root of the zip — Anthropic's instructions require this).
1. Make sure code execution is on: Settings > Capabilities > *Create and edit files* (Enterprise owners: Organization settings > Plugins & skills — both *Code execution and file creation* and *Skills*).
2. Add the skill: sidebar **Plugins** (or claude.ai/plugins) > **Add** > **Upload plugin**, choose the zip. Older interface: Customize > Skills > + > Upload a skill.
3. Start a chat and describe an integration, or ask "use the oic-architecture-designer skill".
Notes: skills are private until you share them; Anthropic publishes no zip size limit for skills (our zip is about 0.5 MB); the frontmatter uses only fields claude.ai accepts (`name`, `description`, `license`, `compatibility`, `metadata`). **Untested** on claude.ai (no account access during packaging).

## Claude Code
Package: `oic-architecture-designer-v0.1.0-beta-claude-code.zip` (a local plugin marketplace).
- **As a plugin (recommended):** unzip, then
  `claude plugin marketplace add <unzipped-folder>` and `claude plugin install oic-architecture-designer@oic-architecture-designer-local`. Try it first without installing: `claude --plugin-dir <unzipped-folder>/plugins/oic-architecture-designer`. Plugin skills are invoked as `/oic-architecture-designer:oic-architecture-designer`.
- **As a personal skill:** copy `plugins/oic-architecture-designer/skills/oic-architecture-designer` to `~/.claude/skills/` (all projects), or to `<project>/.claude/skills/` (one project, can be committed). Invoke with `/oic-architecture-designer`; Claude also loads it automatically when a request matches.
- Claude Code asks permission before running the Python scripts; approve `python` for the session or add a permission rule if you prefer.
Tested: plugin validation, marketplace install, and a real headless invocation (see the validation report).

## Codex (CLI, IDE, ChatGPT desktop app)
Package: `oic-architecture-designer-v0.1.0-beta-codex.zip` (contains `.agents/skills/oic-architecture-designer/`).
1. Unzip into your home folder (user-wide: `$HOME/.agents/skills/…`) or into a repository root (that repository only: `<repo>/.agents/skills/…`). Those are the documented discovery locations; `~/.codex/skills` is **not** a documented location.
2. Restart Codex if the skill does not appear (list skills with `/skills`).
3. Invoke explicitly with `$oic-architecture-designer` or describe the task; `agents/openai.yaml` (included) sets the display name and allows implicit use.
4. Keep the sandbox in the default `workspace-write` mode so the scripts can write results into your workspace.
**Untested** — Codex was not available during packaging. Codex plugin packaging was not attempted (its manifest schema was not verified).

## ChatGPT
Package: `oic-architecture-designer-v0.1.0-beta-chatgpt.zip` (identical content to the Claude zip).
Documented path (OpenAI help article "Skills in ChatGPT"): sidebar **Plugins** > **Skills** tab > add menu > **Upload from your computer**; ChatGPT scans the upload before it becomes available (statuses *Needs Review* / *Blocked*). Skills are offered to eligible **Business, Enterprise, Healthcare and Edu** workspaces and an admin must enable skills and skill uploading. Invoke with `@oic-architecture-designer`.
**Unverified and untested:** OpenAI documents no zip format, size limit or script-execution/network rules for ChatGPT skills, and one OpenAI page says standalone skills run in the ChatGPT *desktop app* (not web). The scripts need Python; if your workspace cannot run them, use the Codex route (the ChatGPT desktop app uses the same local skill folders) or run the tools on your own machine.

## Updating and removing
Replace the installed folder with the newer one (restart the tool if it caches skills). To remove, delete the folder / remove the upload.

## Checksums
`SHA256SUMS` lists every package. Verify before installing: `sha256sum -c SHA256SUMS` (PowerShell: `Get-FileHash <zip> -Algorithm SHA256`).
