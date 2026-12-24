# OIC Architecture Designer (Claude Code plugin)

Turns business requirements, and optionally existing Oracle Integration `.iar` archives, into an architecture proposal, a diagram (offline HTML with SVG and PNG export), an implementation guide, functional test scenarios and a cited review for Oracle Integration Gen3. Oracle facts come only from a bundled, cited knowledge base; unknown facts are reported as not verified.

Setup: Python 3.10 or newer, nothing else (standard library only, no network). After installing, invoke `/oic-architecture-designer:oic-architecture-designer` or describe an integration in plain language. Run `python <skill-folder>/scripts/selftest.py --no-network` to check the installation. Limitations are listed in `skills/oic-architecture-designer/references/limitations.md`. Beta release; designs are proposals and are not validated against an Oracle Integration instance.
