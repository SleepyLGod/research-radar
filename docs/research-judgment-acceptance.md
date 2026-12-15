# Research Judgment: One-Paper Acceptance

## Decision To Make

For an agent-memory project, what should we test next to tell whether a memory mechanism helps
when history conflicts, without mistaking a change in retrieval or scoring for a method gain?
The goal is a research decision, not another long report or a larger graph.

## Baseline And Trial

- Freeze a short, human-readable baseline using the saved, fact- and final-reviewed MemConflict
  and MemGuide reports. Keep MemConflict's history boundary, top-3 white-box setting,
  conflict-type macro-average and simulated interactions. Keep MemGuide's retrieval,
  filtering and answer generation distinct. Do not rank the papers across different setups.
- Pick one previously unprocessed public paper that could change a specific decision above.
  Process it from original source to final Chinese report through the normal CLI. Treat
  discovery, native packaging and delivery as out of scope. Set model routes, call and time
  limits, and failure-stop rules before obtaining live authorization.
- Produce one page alongside the report: prior judgment, what the paper changes (or why it
  changes nothing), the strongest evidence and its conditions, and one concrete next action.

## Pass Or Stop

- **Reliable:** Open the source for every decision-changing assertion. Check method, baseline,
  metric/aggregation, experimental scope and limitation. Do not compare incompatible scores.
  A necessary qualifier that cannot be verified must be visible as a gap; do not state or imply
  the dependent result. A local preview is not a completed report.
- **Useful:** A reader can name the changed judgment, or defend leaving it unchanged, and
  reach the source directly. Compare against the same task using the existing reports alone.
  Record what rereading or source lookup the page saved, and what it missed; do not use
  the claim count as a quality score.
- **Bounded:** Keep the initial result and any specific failure. No repeat until a concrete,
  consequential problem is reproduced. One paper is a workflow check, not a guarantee of quality.

## Offline Gate Before The Trial

The MemConflict offline control reproduced a completeness regression: without explicit result
groups, withholding the macro-average condition still produced a normal paper report. The Chinese
publication plan now records an unverified evaluation scope separately from comparisons with
explicit missing dependencies. No comparison is assigned a dependency based on a role tag alone.
Unrelated rejected facts do not block a report, and complete sibling readings in a mixed run
remain available in a local-only preview. The App can index it as partial, not deliver it.
This is an offline fix, not a new live report or an
assessment of FrugalGPT's outstanding figure/table evidence.
