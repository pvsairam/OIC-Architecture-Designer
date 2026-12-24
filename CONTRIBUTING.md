# Contributing

Thanks for helping. This project is a beta; the most valuable contributions are **sample `.iar` archives analysed by you** (see below), platform test reports, and verified knowledge-base entries.

## Ground rules
1. **No private data.** Never commit client archives (`.iar`, `.par`), identifiers, credentials, wallets, URLs of real systems or screenshots of real environments. Anonymise with `oic-architecture-designer/scripts/anonymize_model.py` and run `python oic-architecture-designer/scripts/check_public_release.py .` before opening a pull request.
2. **No invented Oracle facts.** A knowledge-base entry needs a docs.oracle.com source you actually read (see `references/kb-maintenance.md`): paraphrase, URL, retrieval date, honest verification level. Search-engine summaries are not evidence. Conflicts between Oracle pages go into `caveats`.
3. **Schema validation stays mandatory.** Do not add switches that skip it.
4. **Do not change the approved visual design** (`packaging/design-lock.json` guards it); design changes need an explicit proposal.
5. Keep the skill's scripts standard-library only and Python 3.10 compatible.

## Workflow
```bash
python -m unittest discover -s oic-architecture-designer/tests        # all tests
python tools/build_release.py && python tools/test_release.py         # packages in clean environments
```
Add or change a pattern in `references/patterns.json` together with a scenario in `tests/fixtures/scenarios/` and its expectation; the suite requires every pattern to be exercised end to end.

## Supporting a new construct in the extractor
Add the element to `references/element-registry.json` **only after** verifying its XML in a real archive; include a minimal synthetic test archive (not the real one).
