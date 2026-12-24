# Knowledge-base maintenance

Files: `references/kb/*.json` (validated by `schemas/kb.schema.json` on every load).

Add an entry only after reading the official page (https://docs.oracle.com/…):
1. Paraphrase the fact in your own words (≤600 chars, no long quotations).
2. `source.url` (docs.oracle.com only), `source.title`, `source.retrieved` (today), `source.docRelease` if the page shows a part number/date.
3. `verification`: `fetched` (the reader returned the page's own text and the fact was located in it) or `fetched-summary` (the reader summarised the page). **Search-engine summaries are not evidence** and the schema rejects them. Record conflicts between pages in `caveats`; never reconcile them silently.
4. `appliesFrom` **only** if the documentation names a release; otherwise omit (entries are then "as documented when read").
5. `caveats` for conflicting or partial information. Anything searched but not found goes into the file's `gaps` — never fill a gap from memory.
6. Reference the new id from `patterns.json` / `adapter-selection.json` if relevant; `python -m unittest discover -s tests` checks that all references resolve.

Doc pages change; re-read before relying on an old entry (`retrieved` shows the age).
