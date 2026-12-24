# Security policy

## Reporting a vulnerability
Please report suspected vulnerabilities **privately** through GitHub's *Report a vulnerability* (Security tab → Advisories) rather than a public issue. Include the version, platform, and a minimal reproduction. Never attach real customer archives, credentials or wallet files — use a synthetic archive.

## Scope
The skill reads untrusted `.iar` archives and untrusted XML/JSON. Relevant areas: path traversal, zip bombs, symlinks, XML entity expansion, secret leakage into outputs, and the public-release scanner. Reports of bypasses are welcome.

## Supported versions
Only the latest release (currently the v0.1.0-beta pre-release) receives fixes.

## Design guarantees you can test
Archives are read in memory (never extracted); DTD/entities are rejected; connection properties are never read; outputs are scanned for secret markers before they are written; every document is schema-validated and fails closed.
