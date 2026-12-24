# Security policy

## Reporting a vulnerability

Please report suspected vulnerabilities privately through GitHub's "Report a vulnerability" option (Security tab, then Advisories) instead of opening a public issue. Include the version, platform and a minimal reproduction. Never attach real customer archives, credentials or wallet files. Use a synthetic archive.

## Scope

The skill reads untrusted `.iar` archives and untrusted XML and JSON. Relevant areas are path traversal, zip bombs, symlinks, XML entity expansion, secret leakage into outputs, the public-release scanner and the GitHub Actions workflows. Reports of bypasses are welcome.

## Supported versions

Only the latest release receives fixes.

## Privacy

What the local scripts do:

- They run offline. They make no network calls and send no telemetry.
- They read `.iar` files in memory, never extract them to disk, and never read connection properties such as credentials or wallets.
- They write results only to the folder you choose.

What the scripts cannot control:

- The skill runs inside an AI assistant. Cloud assistants (Claude, ChatGPT and similar) may process the requirements, samples and files you give them, and the results they produce, on their providers' servers under that provider's terms. Offline scripts do not change that.
- If your data is sensitive, check your assistant's data handling terms first, or use a self-hosted or enterprise setting that your organization has approved.
- Do not paste credentials, wallet files, tokens or production data into a requirement. Use placeholders and synthetic samples.
- Before you share a model or output outside your organization, run `anonymize_model.py` and `check_public_release.py`. They catch known patterns, not every possible identifier. Review the result yourself.

## What the project checks before a release

- A scan of the working tree and of the whole git history for secrets, private identifiers and archives.
- A clean-environment test of every package.
- A reproducible build with published SHA-256 checksums.

These checks reduce risk. They do not prove that no sensitive content exists.

## GitHub Actions

- All actions are pinned to full commit SHAs. Dependabot proposes updates.
- Workflows default to `contents: read`. Only the job that creates the draft release has `contents: write`, which GitHub documents as the permission to create a release.
- Workflow inputs and other untrusted values reach shell commands only through environment variables, never by expression substitution in a script. The release tag is validated against a strict pattern and against the `VERSION` file.
- Checkouts do not keep credentials in the local git configuration.
- The release workflow creates a draft. A maintainer reviews and publishes it by hand.

## Design properties you can test

Archives are read in memory, DTDs and entities are rejected, outputs are scanned for secret markers before they are written, and every document is schema-validated and fails closed.
