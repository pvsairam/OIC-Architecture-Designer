# Design Contract v1.2.0 (approved visual design)

Authoritative visual reference: `approved-design-reference.webp` (1672×941).
Machine-readable tokens: `schemas/design-tokens.json`. Data model: `schemas/workflow.schema.json`.
Renderer: `assets/renderer-template.html` + `scripts/build_html.py` (workflow JSON → offline HTML/SVG). Examples: `assets/examples/*.html`. Example diagrams: `docs/gallery/` and `docs/examples/` in the repository.

**Precedence.** (1) The IAR / requirements decide *what* is drawn: nodes, order, nesting, names. (2) The reference image decides *how* it looks. The renderer never reorders, merges, drops or re-nests anything to look better.

## 1. Output formats
| Format | Role |
|---|---|
| HTML with embedded SVG | Primary. Single self-contained file, no network. Animated connectors, zoom/pan, hover titles. |
| Standalone SVG | Same SVG incl. header, dot grid and contours; fonts as stack (no embedding); SMIL pulses kept. |
| PNG | Rasterised from the same SVG at 1×/2×/3× (192 dpi default), pulses frozen at 50 %. |

Accessibility: `<title>`/`<desc>` on the SVG, `<title>` on each node, WCAG AA contrast for all text, `prefers-reduced-motion` stops pulses.

## 2. Canvas
Warm paper `#FCF6EF`, 24 px dot grid (`#D9D2C6`, r=1), header band 68 px (`#FAF5EE`, 1 px rule). Soft sage radial glow bottom-left and thin gold arcs top-right are decorative only, never behind content, and are omitted when `--plain` is requested. Margin 64 px.

## 3. Typography
Inter (bundled, latin subset 300/400/500, inlined as base64 so HTML, SVG and PNG exports are identical offline; SIL OFL 1.1, licence in `assets/fonts/`) → Segoe UI → Helvetica Neue → Arial → system-ui. Non-latin labels fall back to the system font. Scale (px at 1:1): app title 28/500, integration name 26/300, container title 24/500, lane title 21/400, node label 20/400, caption 14/400. Ink `#0F0F0D`, muted `#5B5850`. Fault text `#85461B`.

## 4. Nodes
Sculpted ivory **squircle tiles** (superellipse n≈3.7; trigger/return/stop n≈2.7), 106 px, layered: ambient + contact shadow, ivory body gradient, top-left light, bottom shade, 1.6 px white rim. Icon ≈ 62 px, teal `#0F3A38` (flow) / copper `#A65A24` (transform). Never plain circles or flowchart boxes. Label 16 px below the circle, centred, 20 px type, max 220 px wide, 26 chars; longer labels are middle-ellipsised and the full text goes in `<title>`.
Variants: *decision* kinds (switch) add a 22 px badge top-right; *unknown* kinds use a dashed ring `#B8B1A4` and the `?` glyph and are never dropped.

## 5. Iconography
24-unit grid, 1.75 round stroke, no fill. Colour by group: flow `#123233`, transform `#9C5424`, diagnostic `#484637`, fault `#85461B`, container `#5B5850`. Glyphs for trigger, map, invoke/return and logger are taken from the reference; **all others are PROPOSED** (see specimen §3) and need your approval. Full mapping: `design-tokens.json → iconography`.

## 6. Connectors
- Dotted line, 2.5 px, round caps, dash `1 7`, `#8A8781`, cubic-Bézier with horizontal tangents.
- One travelling pulse per connector: r 4.5 `#37CBB0` with a 9 px blurred halo `#86FFEB`; 2.6 s linear loop; start offset +0.35 s per connector in flow order, so motion reads left→right.
- Connect circle edge to circle edge (not centre). Min length 56 px; if shorter, spacing is increased, never the connector shortened.
- Into/out of a container, the connector ends/starts at the container's border at the node row's y.
- Variants: *fault* connectors `#C9824A` (used for explicit raise-error/jump links), *async* links drawn as long-dash `6 6` with the pulse reversed for callbacks.
- No arrowheads; direction is carried by the pulse and left→right order.
- **Switch and Parallel fan-out (v1.2.0).** The flow fans out to the first action of every branch lane and fans back in from the last action of every lane, so each branch is visibly connected (a single line into the first lane read as "only Route 1"). Fan connectors use the same dotted style and pulse, run flat at the node row, and turn in the open gutter next to the container (34 px outside its border), never across a lane title. Nothing else about the style changed.

## 7. Containers (nested)
| Container | Fill | Border | Radius | Pad | Title |
|---|---|---|---|---|---|
| For each / While | `#F7F2E8` | dotted 1.6 px `#3A3631` | 64 | 28 | "For each · <name>" 24/500 |
| Scope | `#FFFBF5` | dotted 1.6 px | 56 | 24 | "Scope · <name>" |
| Lane (Main, Branch, Otherwise) | `#F8F4EC` | solid `#E8E1D3` | 40 | 24 | lane title 21/400 |
| Fault handler lane | gradient `#FCEACE→#FDECD4` | `#F3D9B4` | 40 | 24 | "Fault handler" (+ " · <FaultName>" only if the source records one), `#85461B` |
Rules: containers nest to any depth, each level insets 28 px; a scope always shows a *Main* lane and one lane per fault handler below it; switch/parallel show one lane per branch (stacked vertically, "Otherwise" last); a container's children are laid out as its own left→right row. The Global Fault Handler is drawn as a full-width fault lane under the whole flow.

## 8. Automatic layout
1. **Row model.** Each node list is one horizontal row, in array order. Container = one cell in its parent row, sized by its content.
2. **Sizes** bottom-up: node cell = max(100, label width) × (100+16+24); container = children row + padding + title; lane stack = sum of lane heights + 24 gaps.
3. **Pitch.** Top level 200, inside containers 232, always raised so adjacent label boxes keep ≥ 12 px gap and connectors ≥ 56 px.
4. **Baseline.** All rows in a stack share one node-centre y; the main row defines the canvas centre line; taller siblings grow downward (fault lanes) not upward.
5. **Width overflow.** Not wrapped in v1: very wide flows are handled by fit-to-screen, zoom and pan. (Row wrapping is a possible later feature.)
   **Link routing.** Non-sequential links run orthogonally with rounded corners above the flow; attachment points are shifted until the path crosses no container or lane title (verified by sampling).
   **Label collision detection.** After layout every label rectangle is tested pairwise; on overlap the row spacing grows by 14 px and layout repeats (max 9 passes). Long labels wrap at camelCase/`_`/`-` into 2 lines, then middle-ellipsise.
6. **Canvas** = content bounds + 64 margin; header excluded from bounds.
7. Deterministic: same model → byte-identical SVG (ids from model ids, no random, no timestamps except in metadata).

## 9. Reference-image discrepancies (decisions requested)
| # | Reference image | IAR (1) `project.xml` | Contract decision |
|---|---|---|---|
| D1 | For each contains Scope | `try Scope1` contains `for ForEach1` (verified, both archives; see docs/PHASE3_FINDINGS.md §1) | Follow the IAR (Scope outside). Awaiting your confirmation. |
| D2 | Fault handler titled "APIInvocationError" | The catch's resourceRef resolves to `wsdlFault faultName="APIInvocationError"` | **Resolved:** shown, derived by the extractor from the archive. A catch without such a reference shows only "Fault handler". |
| D3 | Header "Integration Studio │ Create ERP Suppliers" | Neither string is in the IAR | Header = configurable product label (default "OIC Architecture Designer") │ `integration.name`. |
| D4 | Map labels look like endpoint names; invoke labels likewise | Developer names exist (FTP1, REST2) | Rule L1–L3 below. |
| D5 | Zoom −/+ buttons | n/a | HTML output only, bottom-right, same style; omitted in SVG/PNG. |

**Label rules.** L1 containers, stageFile, logger and other user-named actions use the developer name (`ForEach1`, `Scope1`, `Logger1`, `StageFile1`). L2 map → name of the endpoint/variable it maps to (`mapTarget`), marked `label.from = derived` and verified against WSDL/XSL by the extractor, flagged in diagnostics until verified. L3 trigger/invoke → connection endpoint name (`OrderFileEndpoint`); the developer name (`FTP1`) appears in the tooltip and implementation guide. Return/Stop etc. use the kind default.

## 10. Coverage of OIC Gen3 patterns
Styles: app-driven orchestration, scheduled orchestration, basic routing, file transfer, publish/subscribe. Constructs: trigger (REST, SOAP, schedule, event, any adapter), invoke (any adapter; adapter *type* is data, never an enum of vendors), map, assign, stage file, for-each, while, scope + fault handlers (catch-all/named/unspecified), global fault handler, switch (+otherwise), parallel, notification, logger, wait, local integration call, process call, data stitch, function, raise error/re-throw/throw new fault, stop, return/callback, publish. Anything else the extractor meets becomes `kind: "unknown"` with the original type preserved in `provenance.rawType` and is drawn with the `?` glyph.
This list is my reading of Gen3's action palette from general knowledge; only constructs seen in the two IARs (receive, map, invoke, stageFile, for, try/catch, activityStreamLogger, reply, integrationMetadata, messageTracker) are verified against real archives. Please tell me which other patterns you want guaranteed, and share sample IARs when you can.

## 11. Security contract
The schema has **no** field for connection properties; `source.redactionApplied` must be `true`; fixtures are scanned for secret-like keys in tests. Extractors read only identity fields (instance code, adapter type, display name). Hosts, URLs and wallet/credential data are not modelled in v1.

## 12. Items needing your approval
Proposed (non-reference) glyphs; D1–D3 decisions; header default label; Inter as the font (reference font appears to be a geometric sans such as Google Sans: Inter is the open-licence substitute); label max 26 chars.
