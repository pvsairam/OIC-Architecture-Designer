# Publishing checklist — v0.1.0-beta (nothing here has been executed)

Target repository: `https://github.com/pvsairam/OIC-Architecture-Designer`. Recommended: create it **private** first for the beta testing you approved, and make it public only after the checks below pass.

1. **Review** `docs/VALIDATION_REPORT.md`, the README, `LICENSE`, `THIRD_PARTY_NOTICES.md` and this folder. Run `python tools/scan_git_history.py` and `python tools/test_release.py` once more.
2. **Create the empty repository** on GitHub (no README/licence/gitignore initialisation, so history stays a single clean commit).
3. **Connect and push the clean export** (single commit, tag created locally):
   ```
   git remote add origin https://github.com/pvsairam/OIC-Architecture-Designer.git   # already added in the export
   git push -u origin main
   ```
   Do **not** push anything from the working project folder — only the clean export repository.
4. **Wait for CI** (`.github/workflows/ci.yml`): Linux/Windows/macOS × Python 3.10–3.14, package build, checksum verification, reproducibility check, history scan. Fix failures before release (the matrix has not run yet).
5. **Run the Release workflow** (Actions → "Release (manual…)" → Run workflow, tag `v0.1.0-beta`). It builds and verifies the packages and creates a **draft pre-release**; it never publishes.
6. **Compare** the draft's `SHA256SUMS` with the checksums of the locally built packages (`dist/v0.1.0-beta/SHA256SUMS`); they must be identical (the build is reproducible with the same Python minor version; if they differ, investigate before publishing).
7. **Publish** the draft as a pre-release after reading the notes once more.
8. Repository settings: enable private vulnerability reporting, branch protection on `main`, Dependabot alerts; add repository topics (agent-skill, oracle-integration, claude-code, codex).
9. Flip the repository to **public** only after private testing is complete.
