# Known discrepancies — for future verification

## Scope / For each nesting
An original Oracle Integration designer screenshot used as the visual reference shows a **Scope inside a For each**. Both sample archives examined during development encode the opposite: the orchestration XML places the **For each inside a Scope**, with the fault handler (`catch`) as a sibling of the loop inside the same `try`. No other file in the archives (layout hints, analysis, messages) carries hierarchy information.

Decision: the extractor and renderer **follow the archive**. If the screenshot reflects real designer behaviour (for example a different construct nesting for a different integration style or release), obtain an archive that reproduces it and compare. Until then, treat the screenshot's nesting as unverified.

## Fault handler naming
The screenshot labels the fault handler with a named fault. In the archives, the `catch` carries a reference to a message context whose `wsdlFault` names that fault (indirectly, via the invoked adapter). The extractor resolves this reference; a `catch` without it is shown only as "Fault handler". Catch-all handlers, multiple handlers and the global fault handler were **not** present in the samples and remain unverified.
