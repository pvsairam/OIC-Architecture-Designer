# OIC Architecture Designer v0.1.1-beta (pre-release)

Second beta. It fixes an architecture inaccuracy, makes the diagrams and documentation clearer, adds five reproducible examples and tightens the privacy statement and the release workflow. Designs are proposals. Nothing has been run in an Oracle Integration instance.

## Changes

Architecture accuracy
- The paged-pull, file-to-API, scheduled-sync and Atom-feed patterns now put the fault-handling scope inside the For each loop when the requirement says a failed record must be skipped and the run must continue. Before, the scope surrounded the loop. Oracle documents that processing continues after the scope once its fault handler succeeds, so the old design stopped at the first failed record while its test scenarios and caption promised per-record handling. With an "abort the run" policy the scope still surrounds the loop. The review now warns about a scope around a loop.
- Requirements that the diagram does not contain (notification, duplicate prevention, recovery, retry) are reported as "Incomplete implementation items" in the guide and the model diagnostics. `consistency.json` flags a guide that leaves them out.
- Fixed a contradiction in which the connection table listed documented HCM and SOAP security policies while the recommendations said they were not covered. A new consistency check catches this class of error.

Diagrams
- Switch and Parallel now connect the flow to every branch and back, so no branch looks disconnected. Colours, tiles, type and containers are unchanged.
- Generated Map and Invoke actions have different labels ("Map to X", "Invoke X"). Archive extraction still uses the actions' real names.
- Exported SVG and PNG files no longer cut off the title of narrow diagrams.
- Removed an invalid zero-size shape with negative dimensions from `skill-architecture.svg`.
- Individual high-resolution images and overview sheets are in `docs/gallery/`.

Documentation and examples
- README and the public documentation were rewritten. Installation steps cover Claude Code, Claude.ai, ChatGPT and Codex with PowerShell and bash commands.
- Seven examples in `docs/examples/`: supplier creation (REST), AP invoice import (FBDI), employee import (HDL), BI Publisher report to SFTP, employee routing (Switch), incomplete requirements, and an unsupported pattern. A test fails if the committed example files drift from what the pipeline produces.

Security and privacy
- The privacy text no longer says that nothing leaves your machine. The scripts are offline, but cloud assistants may process what you submit.
- The release workflow reads its input through an environment variable, validates the tag, uses read-only permissions for the build, grants write access only to the job that creates the draft, and no longer keeps checkout credentials.

## Verified, untested and known limitations

See the [README](../../README.md), [platform support](../PLATFORM_SUPPORT.md) and [limitations](../../oic-architecture-designer/references/limitations.md). Claude.ai, Codex and ChatGPT installs remain untested.

## Install

Packages and `SHA256SUMS` are attached to the release. See [INSTALL.md](../INSTALL.md).
