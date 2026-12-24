# Troubleshooting

| Symptom | Cause / fix |
|---|---|
| `python: command not found` / wrong version | Install Python 3.10+. On Windows try `py -3`; on macOS/Linux use `python3`. Run `python --version`. |
| `selftest` fails on "python >= 3.10" | Older interpreter. Use a newer one. |
| Skill does not appear (Claude Code) | Check the path (`~/.claude/skills/oic-architecture-designer/SKILL.md`), run `/reload-skills`, then restart. For plugins: `claude plugin list`. |
| Skill does not appear (Codex) | The folder must be under `$HOME/.agents/skills/` or `<repo>/.agents/skills/` (not `~/.codex/skills`). Restart Codex; `/skills` lists installed skills. |
| Claude.ai says the upload is invalid | The zip root must be the folder `oic-architecture-designer/` (use the provided zip, do not re-zip a parent folder). Make sure code execution is enabled. Report the exact message, Anthropic's help article mentions both `skill.md` and `SKILL.md`. |
| ChatGPT cannot upload / run | Skills are limited to eligible workspaces and admin settings; upload format and script execution are not documented by OpenAI. Use Codex or run the scripts locally. |
| Scripts are blocked / need approval | Allow running `python` for the session. In Codex use `workspace-write`; outputs must go to the workspace. |
| `error: ... failed schema validation` (exit 2) | An input or generated model violates the schema; the listed paths say where. Fix the input, validation is mandatory and cannot be skipped. |
| `BLOCKED: n blocking question(s)` (exit 3) | Answer the questions in `questions.json` and re-run. |
| `No documented pattern matches` | See `design-report.json` > `patternsConsidered.rejected`; adjust the requirement or design manually. |
| Exit code 4 / review `incomplete` | The archive contains constructs the extractor does not know. They are listed; they are drawn as "unknown" and not analysed. |
| `not a valid zip/IAR archive`, `suspicious compression ratio`, `path traversal` | The archive failed a safety check (by design). Re-export it from Oracle Integration. Only single-integration `.iar` files are supported. |
| Diagram text looks different | Open `diagram.html` in a current browser; the Inter font is embedded. Exports (SVG/PNG) embed it too. |
| Diagram appears empty | Browser blocked local scripts; open the file directly, not through a preview that disables JavaScript. |
| Exit code 5 / `CONSISTENCY PROBLEMS` | The generated artifacts contradict each other. Read `consistency.json`; each entry names the problem. Fix the requirement or report a bug. |
| Diagram title is cut off in an exported PNG | Fixed in v0.1.1-beta. Update the skill. |
| Knowledge base says "not verified" | Intentional. See `references/kb/*.json` gaps and `references/limitations.md`. |
| Windows paths with spaces | Quote the paths: `python "C:\path with spaces\scripts\oic_pipeline.py" ...`. |
