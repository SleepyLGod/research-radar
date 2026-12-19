# Chinese Publication: Contracts And Acceptance

Status: unreleased source, updated 2026-12-12. Implementation changes below were exercised
offline unless identified as live. Earlier failed or superseded runs remain in the
[dated history](chinese-publication-history.md); their stopping conditions are not current results.

## Research Brief v2

The earlier MemGuide writing comparison used the same 60 reviewed facts for DeepSeek Flash
and GPT-6.2 Sol with two prompts. It reused one pre-review draft and generated three others.
All four cited the 54 required IDs; one still confused sessions with tasks. Sol's concise
opening and its narrative method example were useful on this paper, not a general ranking.
The four-way comparison was not a final review. See [Writer selection](usage.md#choosing-the-chinese-writer).

**Saved-input diagnosis.** The Reader received the simplified-baseline footnote
(MemGuide v2, p. 6, Table 4) but selected only the adjacent prose for the AutoTOD comparisons.
The original facts and Writer input lacked that qualification. The Reader now requests
the qualifier and its separate source block; old facts are not retroactively amended.

Writer and renderer now use the same original-column selection. An `inline_column` hint
allows a scoped comparison without enumerating every row. It does not approve prose or
replace required facts. The exact published experiment paragraph must still cite the
supporting facts. Offline replay offered Table 3 JGA/DTE and Table 12 Slot Accuracy/ROUGE,
not the disputed BLEU column. No new request or review stage. A later MemGuide Sol draft
stopped at final review under the former per-paragraph coverage contract. Its saved receipts
inform offline regressions, not a successful rerun with the revised review logic.

**Live CLI, LongMemEval v2** (arXiv 2410.10813v2): the isolated run requested
GPT-6.2 Sol/high for reading and Chinese writing and GPT-6 Luna/xhigh for review.
Seven Codex launches took about 25m 41s overall. The result was **partial**: eight result
groups were omitted, method and coverage gaps remained, and not all experimental prose
survived review. The later table/page pointers were checked by offline replay of that
material. They are not newly verified cell values or a fresh end-to-end result.

Single-paper Markdown and daily drafts use the same paragraph links. Optional
`reader_attachments` entries align with the published blocks in `reader_citations`.
An original table excerpt requires a bound, reviewed fact and a complete positioned metric
column. Only identical source grids and row identities can share a comparison. The surrounding
reviewed text supplies conditions; the renderer does not turn proposals into interpretations.
A figure needs a same-source caption citation for inline placement, not a lexical match.
Other figures remain in the gallery. New drafts retain original captions and attribution;
selection hints and unreviewed interpretations are not publication text. Existing drafts
need no migration. Where the evidence supports a table reference but not a full column,
the App, Markdown and WeChat show the supplied table and page without inventing cells.

- Saved revised MemGuide and MemConflict: all 18 and 22 reviewed paragraphs retained.
  MemGuide's former extra fallback remains a fact in the evidence trail. Table 3 reproduced
  all 16 JGA/DTE cells on page 6; both conflicting passages stayed unresolved. No method
  illustration or anecdote was inferred. MemConflict retained K=3 and macro averaging.
- Offline SwiftUI reading and evidence views and narrow WeChat HTML were inspected, not a
  packaged or published article. Historical daily image deduplication was checked separately.
  The four missing DocETL comparisons were covered by a partial-report fixture, not a replay
  of the original run.

## Current Acceptance And Request Boundaries

Two final Chinese reports, **MemConflict** and **MemGuide**, completed the same shared
fact-review, writing and final-review path using saved extractions and original sources.

| Check | Latest result |
| --- | --- |
| MemConflict | 68 retained facts, 22 retained narrative paragraphs, no fallback section |
| MemGuide | 60 retained facts, 18 retained paragraphs, one noncore verified-fact fallback |
| Requested reviewers | Codex `gpt-6-luna/xhigh`, dynamic target-bound v5 schemas |
| Requested writer | DeepSeek `deepseek-flash`, thinking/high, streaming JSON, `max_tokens=131072` |
| Actual batch total | 6 Codex starts and 4 HTTP requests, including both approved local revisions |
| Time | About 33.4 minutes of model stages and 47.9 minutes elapsed, including offline repair/waiting |
| Scope | Saved extraction → fact/method review → Chinese candidate → whole-candidate final review |
| Not exercised | Fresh Reader, ordinary hard-budget CLI end-to-end, packaged App end-to-end |

The batch stopped on a confirmed composition defect: a coherent evaluation-procedure paragraph
was rejected solely because its supported IDs spanned method and measurement indices. The offline
repair removed that organizational prohibition, not evidence checks. Explicit continuation
preserved the original counters and deadline. Subsequent source comparison used the already
authorized one local writing/final revision per paper: restore MemConflict's reviewed main settings,
remove MemGuide's internal grid diagnostic, and narrow AutoTOD/A.I.C. attribution. Only experiment
prose changed; other sections and all fact translations were preserved.

Both reports are **usable for local reading with caveats**, not proof of every factual statement.
Counts describe retained material, not a research-quality score or independent reproduction.
The reports contain no inline claim IDs. Original reports and real user configuration were retained.
Subsequent closeout fixes have offline regressions; the live batch was not rerun after them.

The isolated run used the former `ReaderContextBudget.soft_limit` warnings for conservative byte
estimates; this did not change production defaults or establish served context capacity. Actual Codex
backend identity, internal service requests, usage and monetary cost were not available.
DeepSeek reported its requested alias, not an independently attested backend revision.
The CLI was neither upgraded nor switched during the batch. No extra probe, search, Reader rerun,
transport retry, JSON/quote repair, NVIDIA request or delivery was performed.

## Shared Publication Contract

In v0.7 development, the Writer selects from reviewed facts. Final review checks what
the prose actually uses, including the prerequisites of those results. Reader role
labels are not approval. When a paper
has experimental material but an indexed condition is unverified and not linked to a specific
comparison, `publication_gaps.json` records the unresolved scope separately. The planner does
not assume which comparison depends on that condition. A paper with an unresolved comparison
still stays out of completed daily deep reads.

The CLI still fails publication and can preview other complete readings locally. For App
daily previews, the same scoping as single-paper briefs removes incomplete comparisons
before writing while keeping verified facts needed by independent comparisons or methods.
Even if every paper has gaps, independently approved paragraphs can survive final review.
Papers with no approved prose are excluded. Local Markdown, JSON and HTML distinguish
partial readings from omitted papers and explain the gaps. The reader and ledger can
open the retained readings.
The App marks the report partial, creates no delivery jobs and disables manual delivery.
There is no `article_draft.json` for publishing and no source-history advance. No remaining
reading, invalid review responses and service failures do not qualify for this fallback.

For a single-paper run, independently verified facts continue through regular Chinese writing
and final review even when only the method flow lacks approval. The missing flow is recorded
without reconstructing steps or order from isolated facts; evidence offered for a rejected
connection remains in the fact audit, not the writing input. If at least one paragraph passes
a complete final review, only approved paragraphs enter the brief. Missing results, scope,
and omitted sections are marked separately. If nothing passes or the final response is invalid,
no brief is produced. Existing daily required-coverage and delivery gates remain in place.
An unidentified name in an otherwise matched quote is eligible for existing structured fact
review, not approval. Missing values, unmatched quotes and definite row/column mismatches still
fail locally.

Without a completed article draft, `compose wechat` rejects runs marked failed or missing
comparison evidence rather than rendering their audit claims. Unmarked legacy claim-only
runs remain compatible.

The existing single-paper and daily pipelines retain one research implementation:

1. Reader receives the complete available extracted paper, instructions and schema. Local
   estimates never block full input or trigger excerpts.
2. Source matching and table evidence preserve identity, exact quotations, row/column headers,
   footnotes, comparison scope and experimental conditions. Local eligibility is not approval.
3. Chinese factual composition first obtains explicit fact/method decisions against original sources.
   Method actions, materials and links retain distinct identities; two true actions do not prove order.
4. The Writer leads with the main judgment and its strongest evidence rather than translating
   the entire fact ledger. Omitting an independent outcome is not a coverage failure. For a
   selected outcome, restoring a linked condition ID makes it available for review; it does
   not prove the prose explains it. Table comparisons and source conflicts stay intact.
5. Final review can reuse matching first-pass decisions only for the same review route,
   source and evidence targets. It still evaluates the exact Chinese paragraphs, including
   scope and source contradictions. A valid claim ID alone does not approve a paragraph. Missing,
   foreign or invalid required decisions cannot be cached as a complete review or publish the prose.
   Paragraph support checks accuracy in context. `covered_claim_ids` records only facts actually
   explained there, not every reference. Count explicit coverage across surviving paragraphs
   of the same paper, independent of section or order. A summary may precede the details.
   Structured review cache eligibility checks supported coverage within each paper and batch;
   a cache hit still passes through the final binding and report coverage checks.
   Earlier context can resolve a reference but cannot approve a rejected paragraph. A missing
   condition withholds explicitly dependent comparisons. Remaining coverage gaps are listed in
   `publication_gaps.json` as `uncovered_claim_ids` for a partial single-paper brief; they still
   block a complete daily report.
6. Structured Chinese single-paper and daily reports render only approved reading paragraphs.
   The daily standalone reading Markdown uses the same projection. A paper with no approved
   paragraph does not count as a daily deep read. Facts and original quotes remain in the
   evidence trail. Reader summaries and rejected writing remain in the saved audit records.

English retains one Verifier stage; structured Chinese uses fact review before writing and final
review after writing. Each stage can require multiple requests if input planning
splits targets. Full original source and cross-paragraph context are retained in those requests;
no target or comparison evidence may be silently dropped to fit. An indivisible target stays intact even
when estimated over capacity. Exact supported fact receipts may be reused
only while their target and evidence binding remain unchanged; final prose is reviewed afresh.

For an uncached successful structured Chinese run, writing uses one body request per paper.
Legacy localization can use a separate display request for claims and source summaries.
Daily figures no longer trigger a translation request after final review.
Reader, search, optional quote repair and provider transport retries are separate costs.
These are stage descriptions, not a fixed call budget for arbitrary inputs.

## DocETL Acceptance

The earlier continuation reused 45 receipts and approved 11 additional facts. That attempt
stopped on the old duplicate-translation quantity/prefix check; its exact writer reply was
not retained. After removing the duplicate translation, one real DeepSeek writing request
produced 17 paragraphs from 39 scoped facts. Its first final-review launch failed during
local Codex initialization before a receipt was returned. A later final-only continuation
reused that exact candidate and completed two Codex `gpt-6-luna/xhigh` batches in 3 minutes
43 seconds, with no Reader, Writer, or direct HTTP call in that continuation.

All 17 paragraphs and 39 supporting facts passed the final review. The original 56 fact
receipts stayed unchanged. The delivered report is marked partial: it omits the unverified
contract accuracy, game reviews, declassified articles and BioDEX comparisons, and does not
claim to cover the whole method. Those are evidence follow-ups, not required repairs to ship
the supported text. This demonstrates saved-material publication, not a new Reader or an
end-to-end ordinary CLI or App run.

Offline controls cover the cases the real report did not exercise: a rejected cost paragraph
is absent from the body while its independently verified figures remain in the evidence trail;
a method-only gap does not suppress a separate verified experiment; and daily output does not
replace rejected paragraphs with original facts or Reader summaries.

## Remaining Quality Limits

- MemConflict retains K=3, conflict-type macro-averaging, query-time history and scoped rankings.
  The EUG body definition and Table 7 note disagree; the disputed assertion stays withheld.
- MemGuide retains retrieval/filter/generation distinctions, mixed metrics, pre/post-correction
  stages and generalization limits. Table 4's AutoTOD is a **simplified pipeline** according to
  the footnote. The report limits comparison to the paper's baseline; the separate source-review
  note records that qualification rather than inventing an absent reviewed implementation fact.
- A.I.C.'s body/appendix descriptions are not silently reconciled or independently recalculated.
  Table 6 (5.09 versus 5.05) and Table 12 (10.09 versus 10.90) contain source conflicts. A report
  must attribute discrepancies rather than select the preferred number.
- MemConflict c46 and MemGuide c4 were excluded by pre-model depth/entity checks, not rejected
  by the actual reviewer. They remain documented gaps, not newly resolved acceptance.
- Selected method facts are not an exhaustive workflow. Minor wording and renderer repetition
  remain. Source spot checks do not replace human verification of all retained material.

## App Boundary

Provider records carry optional `reader_contexts` keyed by exact model. The source App can
atomically save declared context capacity, output/thinking and overhead reserves; Python converts
them into the same shared CLI budget type. Failed saves retain the previous valid configuration.
Explicit declarations take precedence over [built-in presets](reader-input-evidence.md).
Both are advisory. Missing estimates do not block preflight, manual or scheduled research.
Credentials are checked for the tasks the selected or scheduled topic actually uses.
The published v0.3.0b1 App/DMG is unchanged. The local development App was updated and
signature-checked; its bundled engine passed offline preflight. This does not establish
live App end-to-end acceptance.

## Verification And Next Gate

Local closeout review reproduced and repaired these engineering defects without another model call:

- Source-block selections keep their original offsets through quote and positioned-table binding;
  identical text on another page is not interchangeable evidence.
- Reader, Chinese composition and legacy fact-review responses are validated before cache writes
  and when reading old entries. Invalid historical replies are misses, not persistent bad hits;
  a later explicitly requested run can therefore incur a new call. Valid abstentions remain distinct
  from malformed or incomplete receipts. Provider errors do not become Reader-format retries.
- Daily fact/final failures retain a failure envelope. If completed final review blocks required
  coverage, its feedback and reviewed claims/readings remain private audit artifacts; no public
  report is produced merely to preserve the failure evidence.
- Swift rejects unknown nested budget fields instead of dropping data that the shared
  Python loader would reject. The former requirement to declare capacity has been removed.

The follow-up repair also validates legacy translation replies before cache writes and on old
cache hits, using the same existing completeness, support-ID and quantity checks. Rejected replies
remain available to the audit projection but cannot become reusable successes. Optional source
gists keep their existing fallback behavior. This is an offline repair,
not a new model-quality or packaged-App acceptance result; an explicit later run may make a fresh
request instead of reusing an invalid cached reply.

Follow-up verification: **2,403 Python tests passed**, with two opt-in frozen-engine cases
initially skipped. The test-only engine was then rebuilt from the same source and its nine-test
Python suite passed with both opt-in cases enabled. **410 Swift tests in 75 suites passed**,
including mixed-language budget admission, the frozen workflow and ledger, saved Chinese report
decoding and Swift configuration export. No additional product-code change was needed for this
rerun. Ruff, changed-file privacy scanning and diff checks passed; independent read-only review
found no further actionable defect.

The earlier restricted Swift attempt failed on temporary-file permissions and clipboard access;
it is retained as a failed attempt, not counted as a passing run. Its 128 logged temporary
directories were subsequently moved to Trash after explicit authorization. The successful rerun
used normal local system access, fake credentials and an engine that blocks network access.
These are offline integration results, not native manual interaction or real-model acceptance.
The distributed App/DMG and real configuration were not changed; earlier deferred manual checks
remain open.

The latest report-delivery checkpoint passed 44 isolated-entry/scope guards. The unchanged shared
source passed 2,344 Python tests with two existing opt-in frozen-engine skips; Ruff, privacy and
diff checks passed. Those results describe that checkpoint, not future edits or skipped tests.

The later closeout review passed **2,395 Python tests**, with the two opt-in frozen-engine tests
then enabled separately in a **nine-test passing run**. **408 Swift tests in 75 suites** passed,
including the explicitly enabled frozen workflow, ledger, report decoding and configuration export.
The actual Swift-encoded declarations also loaded through the production Python converter.
Ruff, source/test/document privacy scans, changed-document links and diff checks passed. The two
latest report HTML hashes are unchanged. No additional real model, search, secret-value access or
delivery was used. Source-ID test fixtures were corrected explicitly where partial-source fixtures
had retained full-paper IDs; strict foreign/stale-selection rejection remains tested.

These are offline engineering checks, not renewed live acceptance of the closeout changes.
Source commits exclude private reports, screenshots, credentials, App/DMG and acceptance runners.
Native accessibility/input checks remain manual; a later packaging or release needs separate approval.

The next live product gate is a normal-configuration CLI run including fresh Reader work, with
explicit routes and an agreed budget. It is not permission to rerun these two final reports,
change models or send content. Deferred App accessibility/multi-display/help-focus checks remain
listed separately in the [roadmap](todo.md).

## Historical Evidence

- [Dated publication checkpoints](chinese-publication-history.md): original failures, fixes,
  request counts, source conflicts and the earlier hard-budget investigation.
- [Reader input and evidence](reader-input-evidence.md): complete-input and source-table boundaries.
- [Reader output reliability](reader-output-reliability.md): schema preparation and historical probes.
- [Reader-to-report audit](reader-chain-audit.md): earlier offline quality baseline, not current status.

No document grants service access or guarantees that any model will always produce a reliable report.
