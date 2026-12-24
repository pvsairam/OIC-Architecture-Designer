# Installation

Version 0.1.1-beta. One skill folder, `oic-architecture-designer/`, is packaged for every platform. Only the small wrapper files differ.

Platform status: only Claude Code is tested. Claude.ai, Claude Desktop, Codex and ChatGPT packages follow each vendor's published format but have not been installed there. Each section below says which it is. See [PLATFORM_SUPPORT.md](PLATFORM_SUPPORT.md) for the evidence.

## 1. Prerequisites

- Python 3.10 or newer where the scripts run. No packages are needed.
- The assistant you want to use.

Check Python:

```powershell
python --version
```

```bash
python3 --version
```

## 2. Download and verify a package

Packages are on the [releases page](https://github.com/pvsairam/OIC-Architecture-Designer/releases). The links below are for v0.1.1-beta. To install another release, change the version in the commands.

| Platform | Package |
|---|---|
| Claude Code | [oic-architecture-designer-v0.1.1-beta-claude-code.zip](https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/v0.1.1-beta/oic-architecture-designer-v0.1.1-beta-claude-code.zip) |
| Claude.ai and Claude Desktop | [oic-architecture-designer-v0.1.1-beta-claude-ai.zip](https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/v0.1.1-beta/oic-architecture-designer-v0.1.1-beta-claude-ai.zip) |
| Codex | [oic-architecture-designer-v0.1.1-beta-codex.zip](https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/v0.1.1-beta/oic-architecture-designer-v0.1.1-beta-codex.zip) |
| ChatGPT | [oic-architecture-designer-v0.1.1-beta-chatgpt.zip](https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/v0.1.1-beta/oic-architecture-designer-v0.1.1-beta-chatgpt.zip) |
| Checksums | [SHA256SUMS](https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/v0.1.1-beta/SHA256SUMS) |

Windows PowerShell (this downloads the Claude Code package; change `claude-code` for another):

```powershell
$v = "v0.1.1-beta"
$base = "https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/$v"
$pkg = "oic-architecture-designer-$v-claude-code.zip"
Invoke-WebRequest "$base/$pkg" -OutFile $pkg
Invoke-WebRequest "$base/SHA256SUMS" -OutFile SHA256SUMS
(Get-FileHash $pkg -Algorithm SHA256).Hash.ToLower()
Select-String -Path SHA256SUMS -Pattern $pkg
```

The two hashes must be identical.

macOS and Linux:

```bash
v=v0.1.1-beta
base=https://github.com/pvsairam/OIC-Architecture-Designer/releases/download/$v
pkg=oic-architecture-designer-$v-claude-code.zip
curl -fLO "$base/$pkg"
curl -fLO "$base/SHA256SUMS"
grep "$pkg" SHA256SUMS | sha256sum -c -        # on macOS: grep "$pkg" SHA256SUMS | shasum -a 256 -c -
```

## 3. Claude Code (tested)

Windows PowerShell:

```powershell
Expand-Archive $pkg -DestinationPath oic-claude-code
claude plugin marketplace add .\oic-claude-code
claude plugin install oic-architecture-designer@oic-architecture-designer-local
```

macOS and Linux:

```bash
unzip "$pkg" -d oic-claude-code
claude plugin marketplace add ./oic-claude-code
claude plugin install oic-architecture-designer@oic-architecture-designer-local
```

To try it without installing: `claude --plugin-dir oic-claude-code/plugins/oic-architecture-designer`.

As a personal skill instead of a plugin, copy the folder `plugins/oic-architecture-designer/skills/oic-architecture-designer` to `~/.claude/skills/` (PowerShell: `$HOME\.claude\skills\`), or into `<project>/.claude/skills/` for one project.

Invoke it with `/oic-architecture-designer:oic-architecture-designer` (plugin) or `/oic-architecture-designer` (personal skill), or describe an integration and let Claude pick the skill. Claude Code asks before running the Python scripts.

Run the self-test from the unzipped folder:

```bash
python3 oic-claude-code/plugins/oic-architecture-designer/skills/oic-architecture-designer/scripts/selftest.py --no-network
```

```powershell
python oic-claude-code\plugins\oic-architecture-designer\skills\oic-architecture-designer\scripts\selftest.py --no-network
```

Update: `claude plugin marketplace update oic-architecture-designer-local`, then `claude plugin update oic-architecture-designer@oic-architecture-designer-local` (after replacing the unzipped folder with the new release).
Uninstall: `claude plugin uninstall oic-architecture-designer@oic-architecture-designer-local`, then `claude plugin marketplace remove oic-architecture-designer-local`.

## 4. Claude.ai and Claude Desktop (not tested)

1. Turn on code execution: Settings, Capabilities, Create and edit files. On Enterprise, an owner must enable code execution and Skills under Organization settings.
2. Open Plugins (claude.ai/plugins), choose Add, then Upload plugin, and select `oic-architecture-designer-v0.1.1-beta-claude-ai.zip`. In older interfaces the path is Customize, Skills, then Upload a skill.
3. Start a chat and describe an integration, or ask Claude to use the oic-architecture-designer skill.

Run the self-test by asking Claude: "Run the oic-architecture-designer self-test." Generated files appear as downloads in the chat. Update by uploading the newer zip. Remove the skill from the same Plugins page.

## 5. Codex (not tested)

Windows PowerShell:

```powershell
Expand-Archive "oic-architecture-designer-$v-codex.zip" -DestinationPath $HOME
```

macOS and Linux:

```bash
unzip "oic-architecture-designer-$v-codex.zip" -d "$HOME"
```

For one repository only, unzip into that repository's root instead. The skill lands in `.agents/skills/oic-architecture-designer/`, which is a documented Codex discovery location. Restart Codex if it does not appear (list skills with `/skills`). Invoke it with `$oic-architecture-designer`, or describe the task.

Self-test: `python3 ~/.agents/skills/oic-architecture-designer/scripts/selftest.py --no-network` (PowerShell: `python $HOME\.agents\skills\oic-architecture-designer\scripts\selftest.py --no-network`).
Update: unzip the new package over the old folder. Uninstall: delete `.agents/skills/oic-architecture-designer`.

## 6. ChatGPT (not tested)

OpenAI's help article "Skills in ChatGPT" describes the path: Plugins, then the Skills tab, then Upload from your computer. Choose `oic-architecture-designer-v0.1.1-beta-chatgpt.zip`. Skills are offered to eligible Business, Enterprise, Healthcare and Edu workspaces, and an admin must enable skills and uploads. Invoke it with `@oic-architecture-designer`.

OpenAI documents no zip format, size limit or rules for running scripts in ChatGPT skills, so this route is unverified. If your workspace cannot run the scripts, use the Codex route, or run the scripts yourself from the source package.

## 7. Where the output goes and how to open it

- Claude Code and Codex write to a folder in your working directory. The skill's default is `oic-out/`.
- Claude.ai and ChatGPT attach the files to the chat.
- Open `diagram.html` by double-clicking it. It works offline in any modern browser.
- Export: the SVG, PNG 2x and PNG 4x buttons in the top right save the diagram. The files download through the browser. Zoom with the buttons or the mouse wheel, and drag to pan.
- Read `guide.md` in any text or Markdown viewer.

## 8. Run from the source package (any platform)

```bash
unzip oic-architecture-designer-v0.1.1-beta-source.zip -d oic-src
cd oic-src
python3 oic-architecture-designer/scripts/oic_pipeline.py requirements docs/examples/05-employee-routing-switch/requirements.json -o oic-out
```
