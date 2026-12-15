# Historical Research And App Checkpoints

These dated records preserve what was checked at each checkpoint. They are not the current
acceptance status, permission to run services, or a claim that changes shipped in a package.
See [current roadmap](todo.md#current-state) and [current Chinese publication status](chinese-publication.md).

## Workspace and beta checkpoints

The sections below are historical. “Current” and “next” refer to the recorded revision.
See [the active plan](todo.md#near-term-execution-order) for outstanding work.

### Historical PR #3 handoff

**2026-12-12.** The source branch covers research and publication,
the native reader and topic workspace, and model configuration. It does not replace the
published v0.3.0b1 App/DMG. Earlier dated checkpoints below describe their own revisions.

- **Offline checks at `0fd762b`:** 2,648 regular Python tests passed. Both opt-in frozen
  integrations also passed separately with the test engine after allowing the harness to
  sample its child process. Swift: 424 tests in 77 suites passed. Ruff, privacy, branch
  diff checks and local bundle signature verification passed. The isolated engine exercised
  a synthetic PDF, report generation and simulated delivery. The production engine passed
  local preflight only. No live research, actual delivery or release was part of this review.
- **Upgrade note:** check [full-paper limits](usage.md#complete-reader-input-unreleased-source)
  for the exact Reader, Verifier and, for Chinese reports, Writer models. The built-in Codex
  verifier moved to GPT-6 Luna earlier in this branch. The later role picker does not switch
  users to the example three-model combination.
- **Research cleanup (offline, compared with `d418535`):** LongMemEval, MemGuide,
  MemConflict and LOTUS retained the same anchor resolutions for all 344 saved claims.
  LOTUS c28 (accuracy at equal latency) became eligible for review, not approved by
  matching the quote. A simulated rejection kept it out. The 225 saved LongMemEval
  and LOTUS decisions decoded identically. A legacy two-paper draft rendered unchanged
  and still populated the ledger; an unversioned receipt was not accepted for reuse.
- **Daily verification:** Replaying the saved LOTUS c28 match without a Verifier
  retained the local evidence but marked the claim `needs_review`. The report was
  `incomplete`; Markdown, WeChat HTML and the App draft omitted the unreviewed result.
- **Pre-merge checks:** 2,641 regular Python tests, both separately enabled frozen tests
  and 424 Swift tests passed. Ruff, privacy and diff checks passed. An isolated
  copy of the native App with the rebuilt offline engine generated one scheduled report;
  restarting preserved the index and did not duplicate jobs. Delivery was simulated.
  For this native test, use the Swift fixture with a local provider and all five daily
  routes. The Python-only config lacks required topic fields; empty routes prevent scheduling.
- **Local App:** updated the daily development bundle in place. Signature and both
  Swift and engine input fingerprints matched. The scheduled workflow above used an
  isolated copy with an offline test engine, not a live run or a release.
- **Manual follow-up:** hosted tests cover reading, evidence navigation, model settings,
  window placement and graph state. Physical input (including evidence clicks and focus
  return), VoiceOver and real display changes still need manual checks.

### Research acceptance history and limits

2026-11-18 follow-up (unreleased): FrugalGPT v1 passed the revised Reader contract and ran
fact review, but stopped before Chinese writing. Replaying the saved decisions separates
37 verified facts from four experimental result groups missing approved support. The source
now plans Chinese coverage once for writing and final review. An affected paper stays out of
completed deep reads; a mixed daily run can retain other final-reviewed papers in
`local_review_preview.md` without creating a delivery draft, registering a successful report,
or advancing source history. This is offline-validated, not a new final FrugalGPT report
or new packaged-App acceptance.

2026-11-21 source review: offline regression tests cover mixed-report and failed-run export
boundaries. An offline MemConflict control reproduced a report silently omitting the unapproved
macro-averaging convention when the Reader supplied no explicit comparison group. The shared
Chinese publication plan now records that gap separately and does not mark the reading complete.
No live incident or unsupported number was observed. See the
[research-judgment acceptance checklist](research-judgment-acceptance.md).

Updated 2026-12-12. Shared source changes are **unreleased**; the published v0.3.0b1
App/DMG has not been rebuilt with them.

- **Implemented:** complete extracted Reader input and explicit budget declarations; scoped
  schemas, exact source/table/method bindings, factual review, one bounded source-selected
  amendment, Chinese composition and final-language review. CLI and App share Python services.
- **Fresh-paper CLI baseline (`6f23f39`):** the normal single-paper CLI, with an isolated
  configuration, read arXiv `2610.00366v1` from the original PDF through final review and wrote a
  partial Chinese report. It took about 17 minutes 12 seconds (four DeepSeek HTTP attempts, four
  Codex launches). The report retained reviewed prose but omitted three result groups; this is
  evidence that the path completes, not a full report-quality pass.
- **Reader-only comparison (`f41b37e`):** DeepSeek `deepseek-flash/high` and Codex
  `gpt-6.2-sol/high` read the same saved full text of arXiv `2610.00366v1` with the same prompt
  and parser. Both parsed on the first attempt (one DeepSeek HTTP request in about 4m 10s, one
  Sol CLI launch in about 4m 46s). Both separated the three recall contrasts and kept recall
  distinct from answer accuracy. Sol cited the Table 1 setup and the abstract for the explicitly
  labeled 95% interval, and flagged the Table 2 and answer-failure inconsistencies. DeepSeek
  alone noted the Table 6 rounding discrepancy. Both applied the 95% label to two other contrasts
  without explicit support in their selected sources. Sol bound key conditions more completely
  in this one trial; this is not a general ranking or a full CLI acceptance. No Verifier or Writer
  ran, and no report was produced.
- **DocETL final-only acceptance:** DocETL's saved Chinese candidate passed two Codex final-review
  batches, retaining 17 paragraphs and 39 supporting facts. The report is partial and the
  original fact receipts are unchanged. This was a final-only continuation, not a fresh
  end-to-end run. See [DocETL acceptance](chinese-publication.md#docetl-acceptance).
- **Earlier LOTUS acceptance:** the saved LOTUS Chinese candidate completed final review without
  rewriting its 56 translations or 15 paragraphs: five Codex `gpt-6-luna/xhigh` launches,
  about 12 minutes 8 seconds, no Reader/Writer rerun or direct HTTP request. Internal CLI
  requests, serving weights, usage and cost remain unknown.
- **Earlier two-paper acceptance:** saved MemConflict and MemGuide materials completed the
  shared fact/write/final path with the documented local revisions. These were saved-material
  continuations, not fresh-paper runs.
- **Research Brief v2:** the [LongMemEval v2 CLI run](chinese-publication.md#research-brief-v2)
  reached a **partial** Chinese report with Sol reading/writing and Luna reviewing.
  Follow-up table references and model selection were checked offline. The signed local
  development App passed offline engine preflight; this was not a live App run or a release.
- **Acceptance limits:** the specific retrieval-depth/query-count and lost-condition cases
  in `f9865d7` and `f41b37e` have offline regressions. A different paper does not verify
  those cases. Operator-declared byte estimates are not measured server context capacity.
- **Current offline repairs:** plain and schema Verifiers receive the prior assertion/evidence
  for amended facts. Reader amendment and subsequent Verifier failures retain their actual
  route in progress, manifest and audit records. These two fixes have no new live acceptance.
  Quantity/cutoff guards preserve ordered values, qualifiers and source bindings.
- **Known quality limits:** c35 remains unapproved because the wrapped-label table has no
  reliable parsed column mapping; the BioDEX row-role diagnostic is misleading, not proof
  of fabricated values. Broad author comparisons are not per-metric wins. Selected method
  facts are not exhaustive; original source conflicts and the prior depth/entity exclusions
  remain documented.
- **Workspace scope:** paper progress, cross-report ledger, explicit saved-paper organization
  and typed relationship browsing exist in unreleased source. Automatic/incremental
  organization and periodic consolidation are not implemented.
- **Material coverage (unreleased):** current source compares saved public deep reads with the
  topic snapshot, distinguishes new papers/versions and changed provenance, and exposes an
  explicit full-scope update through the existing organizer. Source-only reports do not imply
  pending deep reads; unreadable inputs remain unknown. A separately signed native candidate
  passed the offline update/failure/stop and original-evidence navigation flow using a saved
  organizer-response replay; this is not new real-model quality evidence. See the
  [implementation and offline acceptance](superpowers/plans/2026-11-07-knowledge-material-coverage.md).
- **Manual App checks deferred:** VoiceOver, multiple displays, accessibility appearance,
  and help dismissal/focus remain open; offline tests do not replace them.
- **Earlier App/material-coverage verification:** scoped bridge/native reads have
  regressions, including invalidation while the ledger read is pending and retention of the
  existing graph/camera. Full Python: 2,540 passed, two existing opt-in frozen-engine tests
  skipped; Swift: 414 tests in 76 suites passed. Ruff, privacy, diff, bundle/signature checks and
  independent read-only review passed. Original reports remain unchanged; no live call was made.

See [current report quality and checks](chinese-publication.md),
[Reader contract and acceptance](reader-output-reliability.md), and the
[dated LOTUS checkpoints](acceptance-history.md#lotus-v3-checkpoints-2026-11-06).
Earlier failures and test totals remain history, not repeated current blockers.

### Model selection and partial daily readings (2026-12-15)

- **macOS model selection (source, offline):** [three independent roles](usage.md#model-routes)
  in Settings and onboarding, with task-level reasoning effort. Reader follows through to
  topic setup, summaries, citation repair and knowledge organization; separate custom routes
  are preserved and identified. Offline checks cover Sol/medium, Astra/high, Luna/xhigh,
  exact-model budgets, persistence and bilingual layouts. Defaults unchanged. Catalog
  availability is not live account verification. Inherited and overridden efforts are checked
  against the selected built-in model. The three-model combination has not been run end to end.
- **Daily partial reading (decided 2026-12-15):** for Chinese structured readings, exclude a
  paper missing comparison evidence, experimental scope or required final coverage, including
  a paper with no approved prose even when it has no required comparison. The App
  indexes surviving reviewed papers as a local partial report with the omissions explained.
  No publication draft, delivery retry or source-history advance. No surviving reading means
  failure. CLI publication behavior is unchanged. See [publication rules](chinese-publication.md).

### Research Workspace: Earlier Plan and Checkpoints (2026-10-27)

- The native overview, paper previews, reading navigation and source-evidence views are already
  implemented in PR #3. Do not repeatedly reopen accepted presentation work as a prerequisite for
  adding features. Deferred manual checks remain explicit, not an automatic block on all development.
- The user permits continuing related features in the current PR; merge, release or a new branch
  is not a prerequisite. Keep individual feature changes understandable and separately committed
  when authorized.
- **Per-paper research progress: implemented locally; offline tests and review passed.** Reuse
  existing acquisition/reader events, an additive typed protocol field and an App snapshot scoped
  to the current request and topic. Only attempted papers appear; reading completion is not verifier
  acceptance. Stop retains observed results, and a new attempt starts with empty progress. No
  candidate totals or message parsing are used. See the
  [implementation contract](superpowers/plans/2026-10-27-native-paper-progress.md).
- Verification: Python regression **963 passed, 2 opt-in frozen checks skipped**; Swift regression
  **338 tests in 60 suites passed** in the normal macOS graphical environment; Ruff, privacy and
  diff checks passed. Eight native rendered-view captures cover both UI languages, appearances
  and compact/full sizes, using fake queue/engine events. These are not a signed-App popover test.
- Read-only review identified and fixed URL-in-title leakage and identity collisions after audit
  URL truncation/redaction. Regression checks first reproduced both failures, then passed. Runtime
  source IDs are now computed before those transformations. No research, evidence or renderer rule
  was changed; sample Markdown/WeChat HTML stay byte-identical with/without progress forwarding.
- Source-closeout review reproduced an additional URL-redaction gap when a title URL contains an
  apostrophe in its path or query. The complete URL token is now removed before wire output;
  both new regressions first failed and then passed. Final Python checks: **965 passed, 2 opt-in
  checks skipped**; Swift: **339 tests in 60 suites passed**. Earlier signed candidates predate
  this source-only fix and were not rebuilt or replaced by the closeout.
- The per-topic snapshot is in-memory only. Popover/mode/topic changes retain it, but App restart
  does not reconstruct historical paper progress. Queue, reports and existing event artifacts keep
  their current persistence. A fresh separately signed candidate and bounded native offline
  acceptance were completed on 2026-10-28, without changing the old App or real configuration.
  The isolated QA popover showed independent paper states, retained them after stop/reopen, and
  cleared them for a new request; the prior offline report bytes stayed unchanged. It used current
  production views/workflow with a test-only runner and fake credentials (zero value reads), not
  real research. AX button presses were unavailable; public AppStore actions drove run/stop, and
  Escape/controller show drove hide/reopen after local status-item click simulation bounced open.
  Physical pointer, live-service, VoiceOver and multi-screen acceptance are not inferred from it.
- **Overview copy reduction (2026-10-28, unreleased):** removed the repeated research-focus label,
  merged a known running stage into one short headline, and moved the standing paper-progress
  rule into an information popover. Per-paper states, failure reasons/actions, report provenance
  and the reading/verification distinction remain; the active phase keeps an accessibility value.
  No research, protocol, report file or delivery behavior changed. Swift **339 tests in 60 suites**
  and Python **963 passed, 2 opt-in checks skipped**, Ruff, localization validation, privacy and
  diff checks passed. Eight bilingual light/dark compact/full rendered captures were inspected.
  A separate 49.6 MiB candidate has since been built with the existing signing identity; the old
  development App and real configuration were not replaced. An isolated QA executable using
  current production views/workflow and offline replacements supplied 16 owned-popover running/
  failure captures, covering both languages, appearances and sizes. The actual information glyph
  opened the unchanged rule in both languages and sizes. Help dismissal/focus remains unaccepted:
  synthesized Escape/repeated-click handling was inconsistent, and no physical-input defect was
  established. Static text is absent from this environment's AX tree, so visual conclusions come
  from inspected screenshots, not AX-text assertions. Zero real credential reads, no live services
  or delivery, and unchanged report bytes. The test App exited. This feature remains unreleased;
  VoiceOver and other deferred manual checks remain open.
- **Cross-day paper ledger (2026-10-28, unreleased source):** a shared Python projection
  reads saved public report metadata on demand. Paper identities exclude version; occurrences
  retain report, date, version, safe source URL and report-local reading locator. Native Papers
  adds search, all/with-reading/source-only filters, inclusion history and return navigation to
  the original report, public reading and evidence. A v1 reading does not mark source-only v2 as
  read; similar titles do not merge. Missing versions remain unknown and unavailable reports
  are flagged. An in-memory topic/report-reference cache avoids duplicate reads; there is no
  database, idle scan, model stage, copied prose or relationship inference. Offline checks use
  two dated reports, including the production frozen engine and restart loader; report/delivery
  artifacts are not rewritten. Native snapshots are layout evidence, not physical-input proof.
  Candidate-App control-path acceptance is recorded below; physical keyboard search entry,
  help dismissal/focus, VoiceOver and other deferred manual checks remain unaccepted.
  Normal App/configuration and the published Release are unchanged.
  Python **985 passed, 2 opt-in checks skipped**; Swift reported **350 tests in 61 suites passed**,
  with the ledger frozen-engine test enabled and the older frozen-daily/cover opt-ins left off.
  Ruff, localization syntax, privacy, diff and independent frozen-engine bundle/signature checks
  passed. Eight rendered list/history layouts were inspected in both languages and appearances.
  Read-only review findings and its refresh follow-up were reproduced, fixed and rechecked.
- **Independent ledger candidate acceptance (2026-10-28, unreleased):** rebuilt native code and
  the production frozen engine into a separate 50.08 MiB App using the existing certificate and
  unchanged designated signing requirement. Real candidate controls, not a replacement test
  host, exercised two explicitly synthetic dated reports: merged papers, v1 reading vs v2
  source-only, unknown versions, both filters, both original reports, full HTML, public reading,
  evidence quote/location, and return to the selected paper's history. Menu-bar collapse/reopen,
  compact/full retention and restart reconstruction/evidence lookup passed. Draft/HTML/index and
  isolated configuration bytes were unchanged; the normal App and both earlier candidate App
  trees were retained byte-for-byte. Within one session, reopening/navigation reused the ledger
  request; restart rebuilt it. All requests were offline ledger reads, with no research/delivery
  job, real service call or credential-value access. The candidate exited without helper residue.
  Keyboard search remains unaccepted: AX value assignment did not update the binding and
  synthesized text input was inconclusive. Successful filtering is not a keyboard-search claim.
  Native AXPress/owned-control mouse events are bounded automation, not physical-user,
  VoiceOver, multi-display or appearance-accessibility acceptance. No product-code repair,
  replacement of the normal App, Git staging, commit, push or Release update occurred.
  An initial post-acceptance ledger check passed seven tests but failed the evidence-entry
  scroll-offset test; an isolated repeat also observed zero offset. The bounded follow-up below
  diagnoses and fixes that failure rather than dismissing it based on the native control path.
- **Evidence-entry positioning follow-up (2026-10-28, unreleased source):** traced a native reader
  lifecycle race: the one-shot scroll request could run before the scroll layout was ready.
  Waiting longer in the assertion did not replay the missed request. The App now uses the
  scroll-content geometry update for initial positioning and consumes that request once; no
  fixed delay, polling, repeated scroll attempts, protocol or research change was added.
  Native regression cases cover English/Chinese and fresh/preloaded report contents, reaching
  the evidence section, retaining manual scrolling across resize, and switching papers at the
  top. Draft and HTML bytes remain unchanged. Python **985 passed, 2 existing opt-in checks
  skipped**; Swift **350 tests in 61 suites passed**, with the ledger frozen-engine check enabled.
  Ruff, privacy, diff, candidate bundle and existing-signature checks passed. A separately signed
  candidate reused the unchanged frozen engine: actual popover controls reached visible evidence
  without scroll-wheel input, expanded the quote and returned to the original report/history.
  Protected fixture files and old Apps were unchanged; only an offline ledger read was created,
  and the candidate exited without helper residue. This is bounded native automation, not human
  input or accessibility acceptance. Earlier manual limitations remain open. No live services,
  credential-value reads, delivery, staging, commit, push or Release update.
- **Approved source closeout (2026-10-28):** after checks and review, commit the shared ledger
  and protocol separately from native browsing, evidence positioning and acceptance documents,
  then push to the existing Draft PR. Exclude Apps and acceptance artifacts. This does not accept
  the pending manual checks or authorize merging, a Release update, live research or delivery.
  Review regressions additionally cover raw query identity, encoded/non-ASCII reading links and
  evidence positioning after local images settle. Eight native positioning cases use real scroll
  events for user-scroll checks. A fresh isolated native/frozen-engine bundle retains the old
  Apps; earlier manual acceptance limits are unchanged. See the dated ledger plan for details.
- **Confirmed scope: cross-day topic research workspace, with a graph as well as a list.**
  For one topic, accumulate papers across reports, preserve versions and first/latest inclusion,
  and return from each paper to its report, public reading and evidence. This is requested work,
  not an optional visual enhancement. The ledger, native graph, and link evidence are implemented
  in unreleased source; see the dated checkpoints below.
- **Topic paper map / research-question map:** browse the same accumulated records as a list and
  an interactive graph. Paper nodes, question/category groupings and explicitly recorded links
  should support selection, filtering and source/evidence lookup. Incremental updates must retain
  prior provenance; stopping a new run cannot erase earlier topic knowledge. The graph is not just
  a network-shaped decoration or a second independent copy of the ledger.
- **Separate the prerequisites:** first define stable paper-family/version identity and a
  provenance-preserving cross-report index; then define link/group records and their origin;
  finally render the native list/graph from those records. Human groupings, explicit citations,
  model-suggested relations and verified research judgments must remain distinguishable. Graph
  proximity or an automatic cluster is not proof of support, contradiction or scientific consensus.
- **Next agreed direction: topic knowledge organization, not a citation-first graph.** AI proposes
  topic-specific classification facets that the user can adjust. Papers may belong to multiple
  groups; features, reasoned associations and group/topic summaries should help research judgment.
  Keep AI synthesis distinct from verified paper claims, with stable paper/version and source
  provenance. The graph, cards and feature table are views of these records, not separate knowledge.
- Offer automatic organization off/on plus an explicit reorganize action, using one shared job.
  Automatic work processes changed inputs and affected summaries; explicit reorganization may
  reconsider the whole topic without restarting discovery or deep reading. No input changes mean
  no automatic model call. Failed/cancelled organization retains the last successful snapshot.
  Start with an explicitly requested organization of existing materials before automatic updates
  and the native graph. Periodic consolidation may later reuse the same job. This is agreed design,
  not implemented functionality or approval for live calls. Evaluate Graphify against these needs;
  no mandatory dependency or additional background service is approved.
- **Shared knowledge service, offline implementation (2026-10-28):** an explicit Python
  operation now adapts saved public deep reads, reuses ledger paper identity with separate
  version keys, and retains exact report/claim provenance. An injected existing provider returns
  keywords, features, proposed facets, multi-label groups, conservative paper associations,
  bounded synthesis and open questions. Strict validation rejects unknown/cross-paper references;
  cancellation, invalid output, changed inputs or failed promotion retain the previous snapshot.
  This first operation organizes the supplied complete report scope, not an incremental update.
  That service slice did not wire an App/CLI/bridge entry, automatic trigger, confirmed-facet
  editing or native graph; the subsequent manual App connection is recorded below.
  Offline fixtures and a retained two-paper report exercise adaptation/storage only; no real
  model-quality acceptance, secret access, search, rereading or delivery is implied. See the
  [service plan](superpowers/plans/2026-10-28-topic-knowledge-service.md).
- **Manual App organization, offline source candidate (2026-10-28):** the paper ledger now has
  an explicit organization action/status backed by that same service, the existing serialized
  engine queue and terminal-artifact recovery. It uses the configured reader route, not the
  verifier, with a cost confirmation; it does not rediscover/read papers or create delivery jobs.
  Saved snapshot reads are local and do not construct a secret manager. The App shows typed
  snapshot metadata/counts while full source-backed records remain in the Python snapshot.
  Original reports/delivery records stay separate. A separate signed candidate subsequently
  passed automated native-button acceptance with an offline model boundary: cancel confirmation,
  success, stop, failure retaining the old snapshot, and quit/reopen. One untranslated cancel
  label was corrected using the existing translation. Old Apps and saved reports were unchanged;
  no idle test engine/PDF helper remained. This does not establish live organization quality or
  a new resource benchmark. The following slice adds native classification; automatic refresh, a separate organizer-model picker,
  live organization quality and manual keyboard/focus/VoiceOver/multi-display checks remain pending.
  See the [native manual slice](superpowers/plans/2026-10-28-native-manual-knowledge.md).
- **Native classification graph, offline candidate (2026-10-28):** the existing saved-snapshot
  commands now project facets, multi-label group membership, versioned paper cards, features
  and exact saved claim/quote references. Native node connectors represent stored classification
  only, not citations, consensus or verified scientific relationships. Users can select a facet,
  filter by text/multiple keywords, open paper details and their membership/keyword/feature
  evidence, or return through ledger history. Unclassified and source-only papers remain
  accessible; source-only records are not given invented features. Topic selection/filter and
  graph scroll state stay in the existing App presentation model, not a new database.
  Read-only review identified and corrected long-source-quote rejection and inaccessible keyword
  citations. Existing reports and snapshots are not rewritten. Real organization quality,
  automatic/incremental refresh, relation/structure views, facet editing and manual accessibility
  checks are still separate work. An independently signed candidate passed automated Chinese
  native graph/detail, keyword/membership evidence, ledger-history return and close/reopen checks
  using a saved offline snapshot; zero model/research/organization/delivery jobs were created.
  English/dark graph layout was observed, but English-detail automation was blocked, not passed.
  Full Python regression and 372 Swift tests passed; larger-topic/long-scroll and remaining manual
  interaction checks are pending. See the [classification plan](superpowers/plans/2026-10-28-native-classification-graph.md)
  for the exact offline scope; this is not live model-quality or full Demo-parity acceptance.
- **Classification workspace layout, offline candidate (2026-10-29):** aligned topic/view controls
  and node columns, reduced the normal header to two rows, moved snapshot details into on-demand
  information, and replaced dashed edges with shared-stem connectors for stored membership only.
  Six synthetic papers cover two facets, overlapping groups, an unclassified paper and long
  bilingual titles. Eight native hosted layouts cover both languages/appearances at two widths;
  a separate read-only QA App exercised Chinese/light facet switching, empty-result group clearing,
  retained search and unclassified-paper evidence/return. Review corrections preserve stop/notices
  in history and the group clear action when no paper matches. Full Swift regression (377 tests),
  Python regression (two existing opt-in skips), Ruff, privacy, static bundle/signature and diff
  checks passed. Existing reports, bottom-layer sources and old Apps were preserved; no research,
  organization or delivery job ran. Long-list scrolling/restoration, physical keyboard focus/input,
  information-popover dismissal and accessibility/multi-display checks remain manual pending;
  do not treat transient/blocked automation as acceptance. No live classification quality or new
  resource benchmark is claimed. See the [layout plan](superpowers/plans/2026-10-29-classification-workspace-layout.md).
- **Partitioned classification and empty states, offline candidate (2026-10-29):** supersedes the
  connector display above with unframed classification sections and individual paper cards.
  Multi-membership cards retain the same versioned identity and saved evidence; an unclassified
  section remains available. Composite App-only scroll targets distinguish repeated cards without
  changing the protocol or stored knowledge. Classification/ledger/report empty states now keep
  navigation at the top, use a compact message and allow clearing active filters. Regular settings
  collapse repeated explanations; first-use provider guidance, errors and connection-check cost
  warnings remain visible. Full Swift regression passed 380 tests, followed by 22 focused final
  checks; Python regression passed with two existing opt-in skips. Native hosted layouts cover both
  languages/appearances at 640/720-point widths. The separate read-only candidate exercised native
  empty-state positioning/clear actions, multi-membership evidence/return, default-collapsed settings
  and English/dark layout; further scenario details are in the
  [partition plan](superpowers/plans/2026-10-29-partitioned-classification-workspace.md).
  Help expansion/closing and keyboard focus remain manually pending after unreliable automation;
  exact scroll restoration, VoiceOver and multiple displays also remain pending. Fixture labels are
  synthetic, not accepted AI classification. Real organization quality is the next separate task;
  no service call, credential-value read, delivery, Release update or new resource benchmark is implied.
- **Saved semantic relations, local offline slice (2026-10-29):** projects existing undirected
  relations and exact endpoint references to Swift, rather than deriving edges from classification
  membership or similarity. The native paper workspace adds a separate Relations view; classification
  and the ledger remain available. Nodes use actual versioned paper keys, with transient deterministic
  layout, type filtering, relation details and topic-scoped camera/selection. Existing report evidence
  navigation pins the saved report fingerprint and uses the ledger's paper index; changed reports
  cannot silently replace the snapshot source. Python saved-snapshot read and Swift decoding/hosted
  windows were exercised with isolated offline fixtures, not the independent HTML Demo data.
  English/Chinese light/dark captures and local AppKit edge clicks are observed; source-button physical
  input, full popover reopening, accessibility and multiple displays remain manually pending.
  Full regression and final review results are recorded in the
  [relation slice plan](superpowers/plans/2026-10-29-native-semantic-relations.md).
  Final checks passed 1,043 Python tests (two existing opt-in skips), 391 Swift tests, Ruff,
  privacy and diff checks. Read-only review's reversed-endpoint lane overlap was reproduced,
  corrected and re-reviewed. This is still uncommitted local source, not an updated installed App.
  No live model, credential-value read, delivery, shipping App/DMG or Release acceptance is implied.
  Real organization quality, automatic refresh and larger-graph layout remain separate work.
- **Saved semantic relations, independent candidate acceptance (2026-10-29):** supersedes the
  source-only packaging/popover status above. A separate arm64 QA App uses the existing local
  signing identity and isolated synthetic snapshots, preserving previous Apps and real configuration.
  Actual native accessibility button actions opened both endpoint reports and explicitly expanded
  their correct saved quotations. Returning from each paper retained the selected relation, 115%
  zoom and measured node positions; Escape and status-item reopening retained the same view.
  Normal exit left no candidate App/helper process. Read-only engine auditing recorded nine ledger/
  knowledge reads, no forbidden-I/O attempts and no queued/scheduled jobs. Protected report/snapshot
  and source/previous-App hashes stayed unchanged; signature, symlink, arm64 dependency and native
  code/resource path checks passed. The candidate intentionally embeds an isolated QA root and is
  not a shipping package. Only QA setup/timing corrections were needed, not product changes.
  Physical keyboard/VoiceOver, multiple displays, larger graphs and real organization quality remain
  pending; this does not claim Quit/relaunch camera persistence or a new full regression/resource
  benchmark. No real credential, model, search or delivery was accessed; no commit/push or Release
  update occurred. See the [relation slice plan](superpowers/plans/2026-10-29-native-semantic-relations.md).
- **First real knowledge-quality check (2026-10-29):** one isolated native organization job used
  existing MemConflict v1/MemGuide v2 public deep reads and 85 anchored claims. The actual development
  route was DeepSeek `deepseek-flash`, thinking enabled/high; one model HTTP request succeeded without
  research or delivery. Native classification, all four relation reasons/both-paper references and
  both local report/quotation routes were checked against the saved real output. Previous Apps,
  normal configuration and reports remained unchanged; package checks and clean exit passed.
  This supersedes the earlier wholly-unverified real-provider status, not the content-quality gate:
  three of six facets have no groups, two relationship types are overly broad, and some explanation
  clauses omit their specific supporting references despite those facts existing in the input.
  The output is useful for assisted reading, not accepted as a reliable autonomous knowledge map.
  Next: tighten classification/relationship/evidence criteria before a separately approved comparison;
  do not solve weak interpretation with decorative edges or silently rewrite this snapshot. No prompt
  or product changes, second organization, commit/push or Release update occurred. Broader-topic,
  automatic/incremental and manual accessibility gates remain separate. See the
  [quality checkpoint](superpowers/plans/2026-10-29-native-semantic-relations.md#first-real-organization-quality-check).
- **Knowledge prompt revision 2, offline regression (2026-10-29):** tightened populated-facet,
  concrete-relation and clause-to-reference instructions without changing the schema, validator,
  model routes, evidence gate or App. The first real snapshot and its acceptance files remain
  unchanged. A public 34-reference excerpt retains the original weak output; a separate hand-edited
  replay tests the service/storage/projection path, not model quality. Six added cases protect
  revision provenance, legacy readability, exact evidence, and previous-snapshot retention on bad
  citations. Focused/full Python passed (64 focused; 1,049 full with two existing opt-in skips),
  plus Ruff, privacy and whitespace checks. Prompt constraints are not deterministic semantic
  validation: real classification/relationship improvement still needs a separately approved
  comparison. No live call, credential read, UI change, App rebuild, delivery or commit/push occurred.
  See the [prompt revision record](superpowers/plans/2026-10-28-topic-knowledge-service.md#prompt-revision-after-the-first-real-check).
- **Single real knowledge prompt comparison (2026-10-29):** reused v1; ran only v2 once in a
  separate signed candidate. Same two public deep reads, 85 references, question/language and
  input fingerprint; same DeepSeek `deepseek-flash` thinking/high. One organization job/HTTP
  request succeeded. Empty facets decreased 3→0; the broad shared_evaluation edge disappeared;
  specific protocol/metric citations improved. This is partial, not uniform semantic acceptance:
  different_assumption remains weak, an example K=5 became an unqualified setting, and some
  clause references/interpretation labels are still insufficient. Native classification, three
  relation reasons/both source sets and correct endpoint report/quote content were observed.
  Automatic quote positioning is not accepted: final frame review found a target below the visible
  window despite correct accessibility text; follow-up scroll automation lost the transient popover.
  Its cause/manual scroll are separate pending checks, not a UI fix in this slice.
  Protected old results/reports, real configuration, previous Apps and source stayed unchanged;
  bundle/privacy/diff checks and clean exit passed. No research, second organization, delivery,
  product change, commit/push or Release update. One pair does not establish stable model-quality
  improvement or large-topic quality; see the [real comparison record](superpowers/plans/2026-10-28-topic-knowledge-service.md#single-real-v1v2-comparison).
- **Exact knowledge-reference positioning repair (2026-10-29, offline):** the failed comparison
  route discarded the claim index and scrolled only to the evidence section header. This was a
  real App target-selection defect, not resolved by a longer test wait. App navigation now retains
  and range-checks the exact claim index, using the existing post-image-layout scroll; generic
  ledger evidence still targets the section. No prompt, protocol, report or research-policy change.
  Four native reproduction cases first failed and then passed; three new methods cover nine
  parameter combinations including first/late claims, invalid indices and navigation reset.
  Full gates: Python 1,049 passed / two existing opt-in skips, Swift 394 passed, Ruff, privacy and
  whitespace checks. A separately signed read-only candidate opened the saved relation's MemGuide
  claim 7 and MemConflict claim 36 inside the actual visible viewport without manual scrolling;
  explicit disclosure showed each original quote, and return preserved the selected relation.
  New/old organization workspaces, prompt, reports, real configuration and previous Apps retained
  their hashes. No model, search, credential or delivery access; no commit/push or Release update.
  This supersedes the specific automatic-positioning pending item above, not content-quality,
  physical keyboard/VoiceOver or multi-display acceptance. See the
  [repair checkpoint](superpowers/plans/2026-10-29-native-semantic-relations.md#exact-evidence-navigation-repair).
- **Cumulative source review (2026-10-29):** the reviewed set contains 91 allowlisted code,
  test and documentation files, excluding private configuration, certificates, Apps and raw
  acceptance output. Two independent local reviews found no confirmed actionable defect.
  CodeRabbit raised one scope/capacity suggestion: add report/date selection and validate
  multi-week input. The current contract is explicit full-topic organization with a fail-before-call
  size guard; neither scope selection nor large-topic acceptance is implemented. The suggestion is
  retained as follow-up, not reported as an implemented fix or as zero review issues. Bilingual
  guides now make this limitation and the unreleased/partial-quality status explicit. Existing
  report, prompt, result/configuration and previous-App preservation checks passed. No new research,
  credentials or delivery were used for closeout; physical input/accessibility gates remain open.
  Fresh full checks passed: Python 1,049 / two existing skips and Swift 394, plus Ruff, privacy
  and whitespace checks. The first permission-restricted Swift invocation failed at Trash/AppKit
  boundaries; a normal-permission rerun passed without product changes. Intermediate model/service
  source trees also passed their bounded Python checks; optional frozen-workflow gates remain opt-in.
- The original roadmap-only change was followed by explicit approval for offline implementation,
  candidate acceptance and then source closeout in the existing Draft PR. Split per-paper progress
  and copy reduction into signed-off commits; exclude Apps, installers and acceptance artifacts.
  This approval does not authorize live research, credential-value access, delivery, merging or a
  Release update. Graph/link records and deferred manual checks remain separate next steps.

### macOS Local Beta: Current Closeout (2026-10-25)

This is the current work list. Dated checkpoints below retain their original evidence and limits;
their unchecked items are not a second backlog. A later scoped acceptance supersedes an earlier
blocked attempt only for the behavior it actually exercised.

- **Implemented and accepted within the recorded scope:** topic/provider setup, durable research
  queue, one-shot schedules, appearance/language, native popover, report reader, independent
  WeChat/Email operations, cover selection/upload, diagnostics and opt-in notifications.
  Real Gmail, WeChat draft and cover operations were already accepted; do not repeat them merely
  to finish this checklist. Keyboard/focus/sidebar and draft-retention acceptance are recorded
  below. Recent bootstrap/npm launcher/PDF error-boundary and Gregorian-date repairs have offline
  and bounded native acceptance, not new real-provider acceptance.
- **Final App and DMG published:** `ResearchRadar-v0.3.0b1-macos26-arm64.dmg` comes from merged `main`
  commit `e1eca67` and includes version `0.3.0b1`, the Codex diagnostic/privacy repair and preceding
  fixes. The native
  App, PDF helper and production engine were rebuilt with the existing signing identity.
  Read-only package, signature, dependency and embedded-archive/privacy checks passed, followed
  by isolated native startup, existing Chinese-report reading and exit. The old App and DMGs were
  retained; normal configuration was unchanged. No credentials, reports or developer caches are packaged.
- **Recorded offline resource check completed within scope:** the preceding signed App's
  idle/reader samples
  and 20 report reopen/dismiss cycles, 20 standalone non-live engine cycles, and separate frozen
  fake App research/post-start cancellation. See the measurements below; this is not a real-model
  memory profile, cold-first-frame benchmark, exhaustive leak proof or all manual acceptance.
- **Real Codex verification and Chinese reading passed with cached inputs:** after updating the
  selected npm Codex client, one isolated native App run reused both original readings, reviewed
  89 eligible claims with `gpt-5.6-luna/high`, and generated a two-paper Chinese report with 85
  publishable claims. The native reader opened it without garbled Chinese; no delivery ran.
  This closes the cache-to-verification/report/reader check, not a fresh discovery-to-report run.
  The earlier first-use attempt generated a topic and completed reading but failed at verification;
  a complete fresh first-use run is still unverified and needs separate authorization.
- **Deferred by the user, not passed:** VoiceOver speech/activation, multi-display interaction,
  Reduce Transparency/Increase Contrast and remaining broader accessibility/manual coverage.
  These are not blockers for this scoped local beta; do not claim full accessibility acceptance.
- **Known limits:** Keychain authorization can recur across builds/items; the local certificate
  does not establish prompt-free updates. Normal launch uses `ResearchRadar-Dev`, even from a
  copied App. The image is locally signed, not notarized; downloaded/quarantined Gatekeeper
  acceptance and suitability for general distribution remain unverified. Publishing this limited
  Pre-release does not change those limits. No automatic updater or release automation was added.

### macOS App Checkpoint

Checkpoint dates use Asia/Hong_Kong (UTC+08:00); raw logs may show the preceding UTC date.

#### App And DMG Refresh: Offline Acceptance (2026-10-25)

##### Final Package And Pre-release From Merged `main` (`e1eca67`)

- PR #1 passed CodeRabbit and DCO checks and was merged using Rebase and merge. The resulting
  tree matched the checked PR exactly. Python regression passed 945 tests with 2 opt-in frozen
  tests skipped; Swift reported 283 tests passed. Merged-tree Python regression, Ruff and privacy
  checks also passed. No research, provider/search call or report delivery ran for this release.
- Rebuilt native App, PDF helper and production engine from `e1eca67`, retaining the existing
  local signing identity. Versions match: full release `0.3.0b1`, short version `0.3.0`, build `2`.
  Non-live frozen preflight, signatures, dependency/symlink, package/privacy and read-only DMG
  checks passed. The audit inspected 61 regular files and 882 archive entries, without a private
  metadata waiver. The package contains no configuration, credentials, reports or developer caches.
- The final App is 48.6 MiB logically; the DMG is 24,802,070 bytes (23.7 MiB). Its published name is
  `ResearchRadar-v0.3.0b1-macos26-arm64.dmg`; [release notes](releases/v0.3.0b1.md) record its SHA-256.
  An independent DMG copy passed isolated normal startup, existing Chinese-report reading and exit
  without App-owned helpers. No GUI engine request was created. Old Apps/DMGs, normal configuration
  and source/copied report bytes were preserved. This was not a new resource benchmark.
- At 16:20 Asia/Hong_Kong on 2026-10-25, `v0.3.0b1` was published as a Pre-release, not Latest/stable.
  Only the DMG and `SHA256SUMS` were attached. A draft-stage download matched both local files
  byte-for-byte before publication; this does not establish downloaded Gatekeeper acceptance.
  Local ignored evidence is under `.build/release-v0.3.0b1-20261025-e1eca67/`.
  Earlier package/checkpoint records below remain historical and are not the current download.

##### Versioned Refresh From `276a62f`

- Built the native App, PDF helper and Python engine as `0.3.0b1`; App and nested engine metadata
  use short version `0.3.0`, build `2`, and full release identifier `0.3.0b1`. The same signing
  identity and designated requirements were retained. Sanitized-PATH non-live frozen preflight
  confirmed the engine's runtime version.
- `ResearchRadar-0.3.0b1-arm64-20261025-276a62f.dmg` is 23.7 MiB; the App is 48.6 MiB logically.
  Package audit inspected 61 regular files and 882 archive entries, with no private-metadata
  waiver, test engine, configuration, credentials, reports or developer caches. Read-only mounted
  and copied App manifests matched the signed candidate; the image was detached afterward.
- A copy from the image launched through the normal system App entrypoint using isolated local-only
  routes, a paused topic, no schedules and disabled delivery. The existing two-paper/85-claim Chinese
  report opened without garbling; source and copied report bytes were unchanged. Normal exit left
  no App-owned descendants. No GUI engine request, research, live model check, search or delivery ran.
- After acceptance, the old development App was retained by rename and the candidate installed in
  its place. Previous App bytes, all existing DMG hashes and normal configuration remained unchanged.
  Local ignored evidence is under `.build/app-version-20261025-276a62f/`; the release draft records
  the DMG hash. This is not new resource, fresh first-use or downloaded/quarantined Gatekeeper
  acceptance, and no tag or release was created.

##### Earlier Refresh From `e906f95`

- Refreshed the production Python engine from `e906f95`; native source was unchanged, so its
  previously verified UI/resources/PDF helper were reused. App and engine signing requirements
  matched the prior build. Static comparison confirmed the frozen diagnostic functions match
  current source; non-live engine preflight passed.
- The App is 48.6 MiB logically and the compressed DMG is 23.7 MiB. Audit inspected 61 regular
  files and 882 archive entries, with no private build-metadata waiver, test engine, configuration,
  credentials, reports or developer caches. A read-only mount and copied App matched the signed
  candidate. These are package sizes, not a new RSS or startup-performance measurement.
- The DMG copy launched normally with isolated, local-only routes, a paused topic, no schedules
  and disabled delivery. It opened an unchanged existing Chinese report; the screenshot showed
  readable text, contents and the original two-paper/85-claim summary. It exited normally without
  App-owned descendants. No GUI engine request, research, model check, search or delivery ran.
- Installed the verified candidate as the development App only after acceptance. The previous
  App was retained by rename, not deleted; its manifest and old DMG hashes stayed identical.
  Normal configuration and source/copied report hashes were unchanged. The image was detached.
  This remains a locally signed development beta, not notarized or downloaded/quarantined
  Gatekeeper acceptance. Evidence is local and ignored under `.build/app-refresh-20261025/`.

#### Codex Diagnostics And Scoped Live Acceptance (2026-10-24)

- **Repair:** shared CLI failures now include the exit code and redacted head/tail excerpts from
  stderr and stdout within the existing 500-character limit. Known Codex input echoes are removed
  before redaction and clipping. Connection-check excerpts include their truncation marker within
  that same budget, retaining both ends after newline escaping. Local-path redaction omits the
  rest of a path-bearing line, including paths with spaces. This changes diagnostics, not model
  calls, retries, evidence rules or rendering. Previously truncated records cannot recover their
  missing tail. Raw launch/timeout/nonzero-exit exceptions are not chained into tracebacks, so
  their original command/input cannot bypass the redacted message.
- **Offline coverage:** regressions cover long echoed prompts, both output streams, empty output,
  Unicode/CRLF, secret/path/port redaction and small excerpt budgets. The same bounded failure
  reaches pipeline progress and bridge events/error artifacts with the verifier stage preserved.
- **Client compatibility:** the original first-use run completed two readings but its verifier
  command failed. A separately authorized native short probe preserved the explicit server error
  requiring a newer Codex. After updating only the selected npm package from 0.142.1 to 0.164.0,
  a native short probe succeeded. Node, npm, other installations and normal configuration were
  unchanged. This is a tested version, not a universal minimum-version guarantee.
- **Preparation limits:** the first cache replay used a PDF page excerpt instead of its abstract
  and was stopped before any model call. Correcting that input restored both papers' eligibility.
  A terminal-launched replay then stopped during Codex initialization because the terminal sandbox
  blocked its state-directory writes. Neither attempt established model rejection or an App defect;
  neither was silently retried. Subsequent runs had separate authorization.
- **Native result:** the final isolated App copy retained the production UI, queue, supervisor,
  protocol and research pipeline. Its test-only engine supplied the original local PDFs and
  PDF-backed metadata, blocked new reader/anchor requests and omitted optional figure extraction.
  An offline check inside that App first confirmed Codex state-directory access without making
  model calls. No global permissions, credential ACLs or real configuration were changed.
- **One research run passed:** both reading and anchor-repair caches hit; no paper was reread.
  One real `gpt-5.6-luna/high` call reviewed 89 eligible claims and retained 85 publishable claims.
  Three successful localization chunks produced a two-paper Chinese report. The native App saved
  its report record and opened the report with readable Chinese. File hashes were unchanged by
  reading; the isolated App exited with no observed research helpers remaining.
- **Boundaries:** no search, WeChat or email delivery ran in that final replay. Normal App/config
  and original cache hashes were unchanged. This is cache-to-verification/report/reader acceptance,
  not a fresh end-to-end first-use run, image acceptance, or a public installer release. Raw requests,
  reports, screenshots, logs, local paths and receipts stay in ignored local acceptance data; only
  this summary is public. Final evidence: ignored `.build/cache-native-20261024/final-result.json`.
- **Closeout checks:** 946 Python tests and 283 Swift tests passed, with frozen offline workflow
  tests explicitly enabled. Ruff, privacy, bundle/signature and diff checks passed. All 13 public
  Markdown documents and 45 local links were checked; no personal paths, non-example email/IP
  values or credential-like material were found. Read-only review caught and verified the
  newline-clipping and space-containing-path regressions above. Those final diagnostic-only
  follow-ups were tested offline; no live provider or delivery was called again, and the normal
  development App and DMG were not rebuilt during closeout.

#### Current App: Offline Resource And Lifecycle Check (2026-10-24)

- [x] Measured the unchanged signed production development App at `21b464a` with isolated
  per-instance data, disabled delivery/login/notifications/schedules and an unchanged existing
  offline report. External QA sampling, not App background polling, recorded:

  | Phase | Duration | Native App RSS at end | CPU at end | App descendants observed |
  | --- | --- | --- | --- | --- |
  | Hidden, before reading | 300 s | 55.27 MiB | 0% | None |
  | Report visible | 30 s | 106.45 MiB | 0% | None |
  | Hidden after reading | 30 s | 103.31 MiB | 0% | None |
  | Hidden after 20 report cycles | 60 s | 82.62 MiB | 0% | None |

  Initial idle RSS ranged from 52.98 to 83.42 MiB and CPU from 0 to 7.5%; the last samples above
  are not constant-resource guarantees. Native RSS excludes WebKit XPC processes and does not
  measure the total cost of live model/Codex research.
- [x] Twenty real-popover report reopen/dismiss cycles used alternating Escape and status-item
  clicks. The selected report remained available; inspected first/last captures were not blank.
  Per-cycle hidden RSS ranged from 103.97 to 106.33 MiB, ending at 104.38 MiB before the final
  idle period. No persistent monotonic rise or App helper was observed. Six existing Swift
  reader lifecycle tests passed, including dropping the last App WebView reference and mixed
  Chinese/image/formula/anchor rendering. The native measurement does not directly inspect weak
  references or prove that system WebKit processes exit immediately.
- [x] Twenty standalone production-engine non-live preflights (10 success / 10 cancellation)
  left no process groups. These are not App-queue cancellation tests. A separate signed QA App
  with the frozen offline engine completed one native Run Now report with no delivery jobs;
  engine/helper descendants were observed during work and absent afterward. Its sampled native
  App peak was 79.11 MiB, not the aggregate engine/helper peak. A fresh isolated run cancelled
  after `started` finished as `cancelled` and left no descendants; this separate App peaked at
  81.31 MiB. These launches are not one continuous memory curve.
- The earlier native cancellation happened before the engine wrote any terminal/event artifact
  and retained the existing conservative `interrupted` / `terminal_unconfirmed` outcome. It is
  not counted as the successful post-start cancellation. Initial AXPress and test-root permission
  failures were QA-driver/setup issues; only the ignored driver/data were adjusted, not product
  code. The failed attempt artifacts remain available.
- Limits: `/usr/bin/leaks` reported restricted inspection for the signed process; its output is
  not a zero-leak result or an attributable product leak finding. LaunchServices returned the
  production App PID in about 0.61 s, not a measured cold first frame. A later true cold-start or
  long-duration/live-workload profile remains separate; no new performance threshold is claimed.
- [x] The production App is 50,930,309 logical bytes (51,068,928 allocated); its engine is
  46,180,760 logical bytes. Source App, five normal configuration/state files, source report and
  copied report stayed unchanged; the reader test created no jobs, and all QA instances exited.
  Evidence: ignored `.build/beta-closeout-20261024/resources.json`, `summary.json`, native captures,
  engine terminal artifacts and separate fake-job data. No real service, secret-value read,
  upload or send was requested. This does not supersede the explicitly deferred manual gates.

#### Updated Local DMG: Read-only Closeout (2026-10-24)

- [x] At `21b464a`, copied the current signed production development App without rebuilding or
  re-signing it. The new image is `dist/ResearchRadar-local-beta-arm64-20261024-21b464a.dmg`,
  **24,797,977 bytes**, SHA-256
  `524aeae0045d5ec63cb4140c1ba9ccb654bfc4233d561ddd49f3b28f39977fe2`.
  Old images and the existing App were not replaced.
- [x] Image verification and a read-only mount passed. Source, payload and mounted App file/link
  manifests and designated requirements matched; deep/strict signature, arm64 dependency,
  contained-symlink and embedded-archive/private-path checks passed. The mounted volume contained
  only `ResearchRadar.app` and a generic local-beta note. The audit inspected 61 regular files
  and 882 archive entries, with no build-prefix exception or user-data/signing-material inclusion.
- [x] The volume was detached, and the normal App manifest plus five normal configuration/state
  hashes stayed unchanged. This was packaging/read-only inspection, not a new Finder,
  quarantined-download, real-provider or delivery test. Evidence: ignored
  `.build/beta-closeout-20261024/package-result.json` and packaging driver.

#### Gregorian Report Identity: Offline Repair (2026-10-24)

- [x] Reproduced the PR bot's date defect: non-Gregorian schedule calendars generated era/year
  identities rejected by the engine and failed to match existing same-day reports/jobs.
- [x] Added one Core `ReportDate.string(for:timeZone:)` function using Gregorian dates and
  `en_US_POSIX`. Scheduling, Run Now, confirmed Run Again and today's-report comparison reuse
  it. The user's time zone is retained; scheduling hours and display calendars are unchanged.
- [x] Offline regressions cover Gregorian, Buddhist, Hebrew, Japanese and Islamic civil calendars,
  Hong Kong/Los Angeles/UTC day and year boundaries, leap day, same-day report/job suppression,
  unchanged local schedule time and the existing confirmed-retry flow. No system calendar,
  existing report, saved configuration, Python date validation or delivery behavior was changed.
- [x] Full offline Swift regression passed **283 tests**, including the enabled frozen workflow;
  repo hygiene passed **15 tests**. Privacy scan and diff checks passed.
- [x] Rebuilt the development App with the existing signing identity; the designated requirement,
  strict signature, bundle/dependency/private-path checks and non-live frozen preflight passed.
  Its production engine contains no offline fixture modules. The previous App went to Trash.
- [x] Native RED/GREEN acceptance used `-AppleLocale th_TH@calendar=buddhist` only on isolated
  test processes, not system settings. The old native Run Now sent `2569-10-24` and received
  `invalid_report_date`. The updated frontend with a separate frozen offline engine sent
  `2026-10-24` for Run Now, the native Run Again confirmation and the due schedule. The first
  fake report had 1 read / 6 public claims; the explicit rerun normally returned no new content.
  Same-day Run Now reused the scheduled report, and restarting kept exactly one scheduled job.
- [x] The actual updated development App also launched with the isolated completed-report data
  without creating another job. All test instances exited; no App/helper remained. The five
  normal configuration/state hashes and system AppleLocale stayed unchanged. Evidence: ignored
  `.build/date-native-20261024/result.json`, requests, terminal artifacts and native captures.
- The DMG refresh is covered by the current closeout above; real-provider acceptance remains
  separate. No live model/search, credential-value access or sending was used for this repair.

#### Three P2 Repairs: Offline And Native Acceptance (2026-10-24)

- [x] App topic bootstrap now resolves the configured provider/model through the existing shared
  routing function and passes its cancellation event. Missing routes and provider failures are
  not replaced with heuristics; an explicitly local route keeps its existing behavior. The
  shared structured-topic parser accepts a valid model-generated profile for a Chinese input
  without requiring English tokens in the description. Topic/schema validation remains intact.
- [x] The shared Codex provider recognizes the standard npm `env node` shebang and invokes an
  absolute Node runtime with the selected script and original arguments. It honors an existing
  PATH runtime, otherwise checks launcher siblings, the recognized npm prefix and common
  Homebrew/local bin directories; it does not search arbitrary ancestor bin directories, load
  a shell, or widen engine PATH. Native commands, quoted paths and CLI arguments are preserved.
  Missing Node fails before starting a child and is reported by the existing provider diagnostics.
- [x] The App PDF adapter converts only `PDFHelperError` into the existing skippable
  `FigureExtractionError`; helper text-decoding failures are also typed as helper errors.
  Timeout, nonzero exit, malformed JSON and malformed text skip the optional image stage with a
  diagnostic. Programming errors still propagate, and crop safety, same-paper claim binding,
  evidence gates and all renderer implementations remain unchanged.
- [x] Reproduced the original defects before implementation. Final Python regression:
  **913 passed**, with both opt-in frozen integrations enabled; **128** focused tests passed.
  The full Swift suite passed **280** tests, and its queue/report/restart integration passed
  separately against the newly frozen test engine. A complete source/frozen offline daily with
  a failed helper still produced a ready report with **6** publishable claims and no figures.
- [x] Built separate production and offline-test engines without replacing the normal App.
  Sanitized-PATH production preflight, compressed archive/private-path scans, Mach-O dependency
  checks and engine signature verification passed. The production frozen bridge generated a
  Chinese topic through a configured fake model executable and ran an npm-style launcher using
  a fake Node runtime under `/usr/bin:/bin`; network and Keychain were denied for these checks.
  Evidence: ignored `.build/p2-fixes-20261024/` with RED/GREEN logs, frozen checks and report
  artifacts. No real providers, real credentials or real delivery clients were used.
- [x] Updated `dist/ResearchRadar.app` with the repaired production engine, reusing the existing
  local signing certificate and identical designated requirement. Bundle/dependency/private-path
  checks and strict signature verification passed. The previous development App went to Trash;
  the normal configuration, queue, schedules and report-index files retained their original hashes.
- [x] Native offline acceptance used isolated per-instance data. In the updated production App,
  **Generate topic draft** accepted a Chinese-only description and showed the configured fake
  model's profile for review. The npm-style launcher found its fake Node runtime while PATH
  remained `/usr/bin:/bin`; neither is an actual Codex/Node integration test. A separately signed
  QA copy used the frozen offline engine and a deliberately failing helper: native **Run Now**
  produced a ready report (1 read, 6 public claims, no figures) with an image-skip diagnostic.
  **Read report** rendered it; restart preserved the same report and single successful job.
  WeChat/Email were disabled, and no delivery jobs were created. Both test instances exited.
  Evidence: ignored `.build/p2-native-20261024/` (fixtures, native captures and verification).
- [x] Precommit rerun: **913 Python tests** and **280 Swift tests** passed with the frozen
  integrations enabled. Ruff, privacy, bundle/dependency/private-path checks, strict signing,
  diff checks and normal-data preservation checks passed. Evidence: ignored
  `.build/p2-closeout-20261024/`.
- Actual npm/provider acceptance remains separate. The latest closeout image now includes
  these repairs. No API-key values, real providers or sending were used in this checkpoint;
  it adds no UI, protocol command, dependency or auto-retry.

#### System Launch And Initial PR Review Verification (2026-10-24)

- [x] At `c021fc0`, launched the unchanged signed DMG App copy through
  `NSWorkspace.openApplication` / LaunchServices, with a new per-instance data-root override,
  a paused test topic, empty queue/report index/schedules and disabled delivery, login and
  notifications. The system resolved the requested copy, displayed the unique test topic in
  its native popover and required no launch confirmation. Native-menu exit passed; the first
  test-driver AXPress was unsupported, so the identified Quit menu item was clicked instead.
- [x] The two normal App/engine manifests and five normal configuration/state hashes remained
  unchanged. The copy's signature and bytes stayed intact, Gatekeeper still reported
  `assessments enabled`, and quarantine attributes were unchanged. No App/helper under the test
  bundle remained and no research or delivery jobs were created. No provider/search probe,
  credential-value action or sending was requested; bootstrap uses metadata-only credential
  presence queries. Unlike the earlier sandbox-entry test, this was a normal system launch,
  not a claim that LaunchServices inherited the earlier deny-network sandbox.
  Evidence: ignored `.build/system-launch-20261024/result.json` and native captures under
  an isolated temporary directory outside the repository.
- [ ] The local image had no quarantine attribute before this test. No attribute was removed,
  no Gatekeeper rule was changed, and no App was rebuilt or re-signed. This proves the scoped
  local system-launch path, not a physical Finder double-click, downloaded/quarantined
  distribution approval, notarization or final beta acceptance.
- [x] At the initial review checkpoint, verified all three supplied P2 issues against source
  and offline reproductions, without changing production implementation or committed tests.
  Evidence:
  ignored `.build/review-validation-20261024/result.json`; Python socket/Keychain guard and OS
  deny-network sandbox covered these reproductions. The npm-style launcher was a local fake,
  not the real Codex executable; PDF failures used an injected runner, not the native helper.
- [x] **Topic bootstrap route (original defect):** the App handler called `bootstrap_topic_draft()`
  without a provider/model, ignoring the configured route. Route resolution was never called; the pure
  Chinese description failed with no searchable terms. The source/offline repair is recorded
  above; no evidence policy was weakened or heuristic disguised as a model-generated topic.
- [x] **npm Codex runtime (original defect):** the engine's `/usr/bin:/bin` PATH could not resolve
  Node for an accepted `#!/usr/bin/env node` launcher. The offline launcher returned 127. The
  repair above preserves bounded process setup and resolves the configured executable's runtime
  dependency. Finding the launcher still does not establish working connectivity.
- [x] **Optional PDF figures (original defect):** helper timeout, nonzero exit and malformed JSON
  each escaped
  `app_figure_extractor()` as `PDFHelperError`; the pipeline only skips `FigureExtractionError`.
  The typed-error control correctly produced a skipped-figure diagnostic. The repair above
  restores that optional-image boundary without swallowing unrelated failures or changing
  renderer/evidence behavior.

#### Local DMG: Isolated Production Startup And Reader Acceptance (2026-10-24)

- [x] At `2203b39`, mounted the sysconfig-clean image read-only, copied its signed App to an
  independent temporary directory outside the checkout, compared all file bytes/modes/link
  targets, and detached the image. The App was not rebuilt, re-signed or installed over another
  copy. Its production entry/bootstrap ran with an explicit development-data-root override,
  sanitized PATH and an OS sandbox denying network, Keychain access, checkout reads and helper
  execution. This is the actual packaged App, not the earlier fixture UI host.
- [x] Native status-item clicks opened, hid and reopened the anchored popover. Compact/expanded
  transitions retained the selected report. One existing structured offline report rendered
  with its local figure; a second existing bilingual static fixture rendered Chinese/English,
  a local image and static formula text. Its formula contents link navigated to the local
  fragment. Screenshots and native accessibility captures record the actual reader. A second
  launch loaded the isolated persisted report index; both launches quit through the native menu.
- [x] No research jobs or schedules were created, both delivery channels and notifications stayed
  disabled, and no credential-value action was invoked. Final process checks found neither test
  App PID nor an executable under its copied bundle. The two normal App/engine manifests, five
  normal configuration/state hashes, copied report bytes and test App signature stayed unchanged.
  Test-driver compile/label/post-exit inspection errors were corrected; no product-code fix was
  warranted. Evidence: ignored `.build/dmg-launch-20261024/result.json`; native captures and the
  stopped copy remain in an isolated temporary directory outside the repository.
- [ ] This sandboxed entry launch does not establish Finder/LaunchServices, quarantine or
  Gatekeeper installation acceptance, public distribution, or active-research/resource gates.
  Hidden-state AX captures are not proof of weak-reference release or all system WebKit process
  termination. The data override is test-only; the image still defaults to development storage.
  VoiceOver and other previously open manual gates remain separate. No commit or push here.

#### Frozen Python Metadata: Relocatable Build And New Local DMG (2026-10-23)

- [x] Reproduced the privacy gap with compressed PYZ/ZIP fixtures: the old verifier inspected
  outer bytes but missed CPython's embedded builder prefix. A build-only generator now supplies
  the same sysconfig module and variable keys, preserving values except that the Python install
  prefix resolves to `sys._MEIPASS` in a frozen engine. Both production and offline-test specs
  use it. It does not modify installed Python, CLI configuration, research logic or renderers.
- [x] Bundle verification now inspects compressed Python archives and stdlib ZIP entries without
  importing their modules. The old engine is rejected for its sysconfig path; the rebuilt engine
  passes without a module exception. Generic redaction patterns are not mistaken for concrete
  temp-file paths. Tests also protect non-path values and the host sysconfig source/dictionary.
- [x] Python **892 passed**, including the newly rebuilt frozen workflows; **21** focused packaging
  tests, Ruff and the signed isolated engine's non-live sanitized-PATH preflight passed. The
  frozen offline report/PDF/simulated channel check and Swift's one frozen queue/restart test
  passed. A first OS-sandboxed measurement attempt failed because `/bin/ps` could not run; that
  evidence is retained. The successful rerun used the existing parent socket/Keychain guard and
  the test engine's socket/process audit guard, never real providers or sending clients. This
  is not a complete Swift/UI or live-service acceptance claim.
- [x] Assembled and signed only a new isolated App using the existing certificate. Its new
  **24,797,031-byte** DMG passed checksum verification, read-only mount, **61 regular-file /
  36 symlink** equality, dependency/signature and **882 archive-entry** checks, with no builder
  metadata-path exception or personal runtime artifacts found. The image was detached. Existing
  development App, original engine, installed Python sysconfig source and normal App state were
  hash-verified unchanged; the previous image is retained. No original App was overwritten.
  Artifact: ignored `dist/ResearchRadar-local-beta-arm64-20261023-sysconfig-clean.dmg`;
  evidence: `.build/sysconfig-fix-20261023/`, including `result.json`, frozen verification,
  RED/GREEN logs and protected-input manifests.
- [ ] The new image remains a locally signed development build, not an installed or notarized
  release. It still uses the development data root if later launched. VoiceOver, broader native
  acceptance and final resource/lifecycle gates remain separate. No real research, upload,
  delivery, stage, commit or push was performed in this repair.

#### Local Test DMG: Read-only Packaging Check (2026-10-23)

- [x] Packaged the existing `ac73aa4` development App into a local-only arm64 DMG without
  rebuilding, re-signing, installing or launching it. Only the App and a generic local-beta
  notice enter the image; the normal development App and its configuration/state files remain
  unchanged. Existing local certificate and designated requirements are preserved.
- [x] Image checksum verification and read-only mount checks passed. The mounted App matches
  all **61 regular-file hashes/modes and 36 symlink targets**; recursive bundle/dependency and
  deep/strict signature checks passed. Inspected files and **882 Python/archive entries** for
  runtime artifacts, developer output and credential indicators, without reading real secrets.
  No personal configuration, credential files, reports or development caches were found.
  The **24,800,084-byte** image was detached after inspection. This is not installation,
  launch, Gatekeeper or final-beta acceptance, and no reusable release-packaging command was
  added. Ignored artifact: `dist/ResearchRadar-local-beta-arm64-20261023-ac73aa4.dmg`;
  evidence: `.build/local-dmg-20261023/result.json` and command logs.
- [x] The initial image's frozen CPython `_sysconfigdata__darwin_darwin` module retained the builder's Python
  installation prefix in its build metadata. This is not copied user configuration or a
  credential, but the image is **not private-path-free**. The local-beta notice records this
  limitation. The follow-up above resolves it in a new build/image without changing this
  earlier artifact or silently treating its warning as a clean scan.
- [ ] This unchanged development build would still use `ResearchRadar-Dev` if later launched;
  mounting/copying it does not isolate existing user data. Installation/launch, VoiceOver,
  final resource/lifecycle and broader manual gates remain separate. No real service, upload,
  delivery, commit or push was performed during this packaging check.

#### VoiceOver Core Controls: Native AX Inspection, Speech Acceptance Pending (2026-10-23)

- [x] At `ac73aa4`, an isolated, certificate-signed host linked the current production RootView,
  status-item controller and anchored popover with two copied offline report fixtures. It has no
  engine; secret, notification and login-item integrations use offline substitutes. Networking
  is denied by the OS, schedules remain paused, and no real credentials or deliveries are used.
- [x] Read-only native accessibility-tree inspection in English and Simplified Chinese found the
  ResearchRadar menu extra with status help, sidebar controls and entries, Run Now, both dated
  report actions, and the settings controls. Fixture-directed page changes are inspection setup,
  not proof of VoiceOver navigation or activation. Source report bytes and normal configuration
  and state files were preserved. No product-code defect was established or fix added.
- [ ] Actual VoiceOver speech, core-control traversal and activation await user-assisted
  acceptance. VoiceOver was off during the recorded AX inspection; the App did not enable it
  or change system accessibility preferences. Do not count names in the AX tree as a successful
  screen-reader test. Ignored evidence: `.build/voiceover-20261023/`, including build fingerprints,
  per-language/page AX captures and `ax-summary.json`. Production-bootstrap, wider forms and
  multi-display acceptance remain separate.

#### Keyboard Navigation: Focus Fix And Bounded Native Acceptance (2026-10-23)

- [x] Reproduced invisible expanded-workspace controls receiving Tab focus in compact mode.
  The regression failed because the retained sidebar could still become a native key view.
  A private native container now hides the retained workspace instead of relying on opacity
  and hit testing; its hosted root remains stable and observes the existing stores directly.
  No engine, renderer, scheduler, keyboard shortcut or dependency was added.
- [x] Regressions verify the hidden sidebar leaves keyboard navigation, the same sidebar returns
  on expansion, and compact mode releases the actual reader/WebView while retaining report
  selection and unchanged HTML. A non-secret unsaved Author also survived native mode changes.
  An intermediate re-rooting implementation produced AttributeGraph warnings; it was removed.
  The final isolated launches did not produce those warnings.
- [x] The user enabled macOS Keyboard Navigation; the App did not change the global preference.
  The user then confirmed real Tab/Shift+Tab movement through Chinese Settings. Earlier isolated
  English/Chinese runs exercised safe sidebar/mode controls with visible focus; Space activated
  those controls, while Return did not activate the non-default expand button. This is not a
  claim that Return activates every macOS button or that every form was checked.
- [x] Final offline checks passed: Python **885**, Swift **280 across 48 suites**, including the
  enabled frozen workflows, Ruff, privacy and diff checks. Read-only review found no actionable
  issues. All native hosts had no engine, a forbidden secret-value backend and denied networking.
- [x] After the final-source English/Chinese automation was interrupted by transient-popover
  focus loss, the user completed manual acceptance in the isolated native popover and confirmed
  both languages worked: Tab/Shift+Tab focus movement, Space activation, sidebar toggling and
  compact/full switching. The host used the current production UI components, no engine,
  offline secret/system-service substitutes and OS-denied networking. Neither interrupted
  automation run is counted as passing. The development App was rebuilt with the existing
  signing identity and unchanged designated requirement; normal configuration and state files
  were unchanged. Evidence: ignored `.build/keyboard-manual-20261023/` and
  `.build/keyboard-qa-20261023/`, including `native-final.json` and RED/GREEN logs.
- [ ] Broader form coverage, VoiceOver, multi-display and production-bootstrap keyboard
  acceptance remain separate; this bounded manual result does not close those gates.

#### Unsaved Draft Retention: Bounded Native Acceptance (2026-10-23)

- [x] At `e41b74a`, an isolated host linked unchanged production RootView, Settings, AppStore,
  StatusItemController and the default transient WindowCoordinator. A non-secret Author field
  was edited through accessibility without pressing Save. CGEvent Escape, a click in an inert
  owned window outside the popover, and native compact/expand controls each preserved the draft
  after reopening. Settings navigation and the preselected nondefault topic/report also remained.
- [x] Eight snapshots confirmed the saved Author was unchanged, zero jobs and secret-value
  accesses, and the same topic/report selection. Networking was denied and no engine was present.
  Four real App data files and linked production objects stayed byte-identical; the QA App exited.
  No product fix was needed. Evidence: ignored `.build/draft-retention-20261023/acceptance.json`.
- This covers one field and simulated native input, not human typing, every form, production
  bootstrap, background-job continuity, unsaved drafts across process restart, VoiceOver or
  multi-display behavior. Those broader gates remain open.

#### Codex Executable Paths (2026-10-23)

- [x] The App configuration adapter encodes a literal executable path for the shared CLI provider;
  daily admission decodes and validates that single executable before research starts. Paths with
  spaces, Chinese characters, quotes or shell metacharacters are not split into extra arguments.
  CLI command strings retain quoted-path and additional-argument support.
- [x] Offline regressions cover App configuration through daily admission and provider invocation,
  plus a real local fake executable with CLI arguments. No real Codex or provider is called.
- [x] Rebuilt the development App with its existing local signing identity; bundle checks and the
  non-live frozen preflight passed. The user selected a local executable whose path contains spaces
  and Chinese characters in the production file picker hosted in an isolated native settings window.
  A new QA process restored the exact path and displayed `Executable found`; saved configuration
  bytes were unchanged. Shared configuration conversion kept it as one executable token. The selected
  executable was never started, no secret values were read, and the real config/queue/report index/schedules were unchanged.
- [x] Confirmed the production `StatusItemController`, `WindowCoordinator` and settings flow in a
  separate isolated host, retaining the default transient popover rather than using a stable window.
  Cancellation left configuration unchanged; the user selected the spaced/Chinese fixture through
  the native picker, and status-button hide/reopen preserved it. A new process restored the same
  configuration bytes; three CGEvent-based pointer open/hide cycles then passed with the path
  intact. No engine or real credentials were available, and the four real data files stayed unchanged.
  AX-driven sequences had inconsistent open/hide observations; their failure logs are retained and
  are not treated as passing automation. This does not cover production application bootstrap,
  real Codex login, model access or paper-verification quality.

#### Three-State Offline Resource Check (2026-10-22)

- [x] Reused current release module objects at `ec5a5fd` and an existing frozen offline report,
  copied byte-for-byte. The isolated native host mounts production `ResearchRadarRootView`,
  `WindowCoordinator` and the restricted reader. It has no engine, real secret store, schedules
  or notification client activation; networking is denied. Signal-driven test actions add no
  App polling loop. This is not production-bootstrap or active-research resource acceptance.
- [x] Before opening any report, 300 seconds / 61 external samples observed no reader/WebView
  or descendants. Native-process RSS ended at **52.16 MiB** (range **34.00-77.95 MiB**, including
  startup/transient variation); final sampled CPU was **0.0%**. The sampled CPU mean was 0.61%,
  including the initial 27.2% startup sample; `ps` samples are not integrated CPU/energy readings.
- [x] A first 30-second reading attempt was interrupted by transient-popover dismissal. Retained
  that failed attempt, then restarted the same signed host for the two remaining states. The
  successful 30-second reading sample kept exactly one loaded WebView; RSS ended at **100.86 MiB**.
  After explicit collapse and 60 seconds, both reader-host and WebView weak references were nil,
  the view tree had neither object, and report selection remained intact. RSS ended at **81.23
  MiB**, with sampled CPU 0.0% throughout the collapsed interval. These are two host launches,
  not a continuous same-process idle-to-reading memory curve or a long-term leak test.
- [x] No descendants or research/PDF helpers remained. WebKit XPC candidates were recorded
  separately without claiming attribution from parent PID alone; the newly observed reading
  candidates were absent by the final collapsed sample. Native RSS excludes those system
  processes and is not total reader memory. Secret-value accesses were zero; original App data,
  source report bytes and release inputs stayed unchanged. No product-code fix was warranted.
  Evidence: ignored `.build/resource-three-state-20261022/resources.json` and
  `reader-followup.json`. Wider multi-cycle, production startup and accessibility gates remain
  separate. No research, upload, delivery, commit or push was performed.
- [x] On 2026-10-23, moved only the temporary `ResourceAcceptance.app` to Trash after explicit
  user approval. The normal development App executable and Info.plist hashes stayed unchanged.
  Retained ignored measurement evidence and confirmed its values against this checkpoint;
  repository-hygiene tests passed (15 tests). Cleanup did not rerun research or send anything.

#### Report Completion/Failure Notifications: Offline And Native Acceptance (2026-10-22)

- [x] Added an explicit, default-off Settings switch. Only enabling it may request notification
  permission. Opening the App/settings, saving schedules and finishing tasks never request it.
  The App-only preference is atomically saved in runtime state; old state defaults to disabled.
- [x] Reused durable research job/report outcomes after queue persistence. Effective public reports
  and failed/interrupted research notify; empty results, cancellations and channel delivery do not.
  No engine command, pipeline change, timer, background helper or external dependency was added.
- [x] Fixed English/Chinese text and known public failure stages exclude topic/report prose,
  raw errors, credentials, accounts and paths. Click targets are UUIDs revalidated against local
  state before opening the corresponding report or Diagnostics. Reminders are session-deduplicated;
  launch reconciliation does not replay historical notifications or retry uncertain submissions.
- [x] Offline tests cover permission denial/errors, saving failure, legacy state, disabling during
  authorization lookup, private canaries, deduplication, actual queue success/failure and restart.
  Failed notification submission leaves successful reports and research errors unchanged.
- [x] Swift **274 tests across 48 suites**, Python **870 passed** with frozen workflows enabled,
  Ruff, privacy and diff checks passed. Native English/Chinese Settings controls were enabled and
  disabled with a fake notification client: no permission access before clicking, one simulated
  request, and correct persisted preferences. Evidence: ignored `.build/notifications-20261022/`
  and `.build/notifications-focused-20261022.log`.
- [x] Read-only review identified forced-cancel failure reminders and compact-mode navigation
  after a preference-write failure. Both were fixed with regressions; re-review found no new
  concrete issues. Cancellation stays observable until notification eligibility is decided;
  a transient expanded Diagnostics fallback does not pretend a failed preference save succeeded.
- [x] Reassembled and opened the development App with the existing local signing certificate;
  bundle/signature validation and non-live dependency preflight passed. The notification switch
  remains off. All existing configuration, report and job files stayed byte-identical; no engine,
  PDF helper or offline QA window was left running. Build evidence: the ignored slice directory's
  `bundle.log`.
- [x] Separate native acceptance used isolated offline reports and simulated failures with the
  existing signing identity. The user allowed the real macOS permission prompt; success-banner
  activation selected its report, and failure-banner activation opened Diagnostics. Fixed a
  navigation action clearing the notified failure code; its regression and all 274 Swift tests
  passed. The final single-instance check retained `model_transport_failed` with the popover open.
  Four local test notifications were delivered (one success and three distinct failure fixtures).
  Earlier overlapping QA instances were stopped; the clean final check is the acceptance evidence.
  Evidence: ignored `.build/notification-system-20261022/`. No research, upload or delivery ran.
- [x] Precommit reruns passed: Python **870**, Swift **274**, Ruff, privacy, bundle and signature
  checks. Staged CodeRabbit review covered all 16 files, including new services/tests. Removed
  iOS-only `ephemeral` authorization handling after checking the macOS SDK; message assertions now
  require a value before inspecting it. The suggested extra expanded-mode fallback was redundant:
  successful notification navigation already persists full mode; failed saves use the fallback.
  Evidence: ignored `precommit-coderabbit*.ndjson` and `precommit-*.log` in the native slice directory.
- [ ] Native routing evidence does not establish report-body rendering from the unavailable final
  screenshot. Partial-delivery/unknown-delivery notifications, DMG and other final gates remain
  separate; previously pending broader manual gates are not closed by this notification check.

#### Copy Redacted Diagnostics: Implementation And Acceptance (2026-10-22)

- [x] Added the bilingual copy action and local success/failure feedback in Diagnostics. A small
  App-only allowlist projection copies platform/app versions, supported configured routes,
  typed runtime/task/report/channel state and known error codes. It never serializes raw
  configuration, error prose, topic text/IDs, account details, paths or report contents.
- [x] Copying only uses existing in-memory state and local platform metadata. It does not query
  Keychain, run preflight, start an engine, write state, upload or send. Unrecorded versions and
  unknown/custom identifiers use fixed placeholders instead of raw values.
- [x] Offline tests cover selected-topic isolation, private-value canaries, unchanged App state,
  no extra credential access, empty state, bounded version parsing and bilingual layout. Native
  copy-button actions in separate English/Chinese offline windows wrote only to private test
  pasteboards with fake credentials and no engine; both returned the expected safe failure state.
  In-process SwiftUI AX traversal did not expose the control, so native clicking was checked
  outside the unit-test host, not claimed from component rendering.
- [x] Swift **260 tests across 47 suites**, Python **870 passed** with frozen workflows enabled,
  release compilation, Ruff, privacy and diff checks passed. Swift/native checks ran with OS
  networking denied. The initial Python OS-sandbox attempt passed 868 tests but blocked `/bin/ps`
  in `test_frozen_accepts_actual_swift_config` and `test_frozen_pipeline_and_delivery`; both passed
  in the full rerun using Python socket/DNS/Keychain-read guards and the existing frozen child's
  external-IO block. Original sandbox failures are retained, not counted as product regressions.
  Review was local and read-only; no networked reviewer was invoked.
- [x] On 2026-10-22, rebuilt and opened the development App using the existing local signing
  certificate. App and engine designated requirements were unchanged; configuration, reports and
  job artifacts remained byte-identical. Swift **260 tests across 47 suites**, bundle validation,
  signature checks, non-live dependency preflight and privacy scan passed. The user accepted the
  native copy button. No real credentials, research, upload or delivery were invoked for acceptance.
  Build evidence: ignored `.build/diagnostics-update-20261022.log`.
- Notifications, complete diagnostics tooling and the remaining manual/resource gates are outside
  this slice. Cross-version Keychain authorization remains a separate known limitation. Original
  offline evidence: ignored `.build/diagnostics-20261021/`.

#### App WeChat Cover Entry: Implementation And Acceptance (2026-10-21)

- [x] Added selection, a bounded local preview and explicit upload confirmation in WeChat
  Settings. PNG/JPEG inputs are limited to 2 MiB and 40 megapixels by App policy. Original images
  are not edited; the confirmed bytes are staged privately and bound to the result by SHA-256.
- [x] Reused the single engine execution gate and existing permanent-material client. A separate
  typed `upload_wechat_cover` command returns a receipt, not a research or delivery job. Only the
  App applies a confirmed media ID through its existing atomic configuration writer; reports,
  channel results, author, enabled state and CLI behavior are unchanged.
- [x] Offline tests cover invalid images/paths, stale selection/credentials, uncertain outcomes,
  wrong result hashes, persisted cover ID and retrying only local saving after upload success.
  Selection/layout performs no credential-value reads. Upload is never automatically retried.
- [x] Python **868 passed / 2 skipped**; Swift **255 tests across 46 suites**, with both frozen
  workflow tests explicitly enabled. The cover-focused suite also passed all ten tests after
  the latest JPEG and component-capture checks. Ruff, privacy, diff, release, bundle, signing
  and non-live bundled preflight checks passed. Read-only review found and verified closure of
  a path re-read race: multipart now uses the validated bytes, not a second file read. Frozen
  testing also caught and fixed equivalent system-directory aliases without relaxing job scope.
  Evidence is retained in ignored `.build/wechat-cover-20261021/`.
- [x] During offline checks, real saved cover and report/email hashes remained unchanged, with
  the same 12 historical jobs, zero new/active jobs and no leftover engine/PDF helper.
  No actual upload or delivery ran during those checks.
- [x] Native-control acceptance in an isolated host using the current production views:
  opened the file picker, cancelled before selection, selected the PNG fixture, visually checked
  its preview and dimensions, cancelled upload confirmation, cancelled replacement selection,
  and reopened the menu-bar popover with the selection retained. Existing cover ID was unchanged;
  engine starts, credential-value reads/writes and jobs remained zero. Real App configuration,
  queue and report index retain their hashes. Evidence and native-window screenshots are in
  ignored `.build/wechat-cover-native-20261021/`.
- [x] Separately authorized one live cover upload from the actual staged App's native picker and
  confirmation button, using existing configuration and the same test PNG. Cancellation was
  checked first; a one-shot guard prevented a second confirmation. WeChat returned a successful
  receipt, the image hash matched, and the native UI showed **Uploaded and saved for future
  drafts**. Only the default cover ID changed. The 12 historical queue jobs, report index and
  262 workspace-file hashes were unchanged; exactly one new engine request was for cover upload,
  not research or delivery. No engine/PDF helper remained. Evidence and native screenshot:
  ignored `.build/wechat-cover-live-20261021/`.
- No draft, research, email, automatic retry, commit or push ran in live cover acceptance.
  The uploaded test image is now the default cover; existing drafts are unaffected. Native
  automation used accessibility and guarded synthetic input, not physical-user input. Other
  manual accessibility/multi-display gates remain separate.
- [x] Precommit rerun: Python **870 passed, no skips** and Swift **255 tests across 46 suites**
  with both frozen workflow checks enabled against a freshly built, network-blocked test engine.
  Ruff, privacy, diff, release/bundle/signing verification and non-live bundled preflight passed.
  CodeRabbit reviewed all 30 changed files and raised 0 issues. No additional live operation ran;
  real queue/report/workspace hashes and the single confirmed cover receipt remain unchanged.
  Logs are retained in ignored `.build/wechat-cover-precommit-20261021/`.

#### WeChat Entry: Restart Acceptance (2026-10-21)

- [x] Cold-launched the staged development App and opened the existing report through the native
  status item. Its WeChat row still shows **Draft created**, and its email row still shows **Sent**.
  The saved queue remains at 12 historical jobs with no active or new job. All schedules remain
  paused; no research, search, credential-value read, draft creation or email was requested.
- [x] Original `article_draft.json`, `wechat.html`, `daily.md` and the prior email result retain
  their acceptance hashes. Native restart evidence is in ignored
  `.build/wechat-precommit-20261021/native-restart.json`.
- [x] Precommit checks passed: Python **856 passed / 2 skipped**, Swift **245 tests across 45
  suites** with the rebuilt offline frozen workflow explicitly enabled, Ruff, privacy, diff,
  release build, bundle verification, deep/strict signing and non-live bundled preflight.
  Independent read-only review found no concrete issue. The newly staged App was cold-launched
  and checked again: the same delivery states and queue remain, with no idle engine/PDF helper.
  Build and frozen-workflow evidence is retained in ignored `.build/wechat-precommit-20261021/`.
- This completes the successful WeChat record's native restart check, not the remaining cover
  upload, notification, packaging or broader manual/resource gates.

#### Native WeChat Draft: User Acceptance Passed (2026-10-20)

- [x] Under fresh authorization, operated the real App confirmation/cancel flow and then
  dispatched exactly one creation confirmation for the existing Chinese report and saved cover.
  One new WeChat job, `A14D5064-BCD9-48A5-8D7E-4E892778620B`, succeeded at **15:49:22 HKT**.
- [x] WeChat returned `created`, `draft_created=true` and a nonempty draft media ID. Six body
  images were uploaded, the configured cover was reused, and the request remained draft-only
  with `auto_publish=false`. No research, email, publication or broadcast was requested.
- [x] Native report UI displays **Draft created** while email remains **Sent**. The successful
  WeChat record is persisted in the report index. Original draft, preview, daily Markdown and
  prior email result remain byte-identical; the saved queue has 12 jobs, none active, with only
  one new job in this authorization. All schedules remain paused. No commit or push performed.
- Evidence is retained in ignored `.build/wechat-native-20261020-retry2/`. The previous token
  failures remain historical unknown attempts; no speculative code fix or history rewrite was
  used to mark them successful. Their root cause remains unresolved, but no longer blocks this
  successful native attempt.
- [x] After being asked to inspect the new draft's Chinese text, image placement and cover in the
  WeChat backend, the user confirmed this slice can close. This is user visual acceptance,
  separate from API/native success.
- Cover upload, notifications, DMG and earlier manual/resource gates remain separate. Native
  restart acceptance of this successful WeChat record was completed on 2026-10-21 above.

#### WeChat Token Diagnosis Follow-up (2026-10-20)

- The user confirmed account identity and that the rejected IP was already listed. Do not treat
  the previous 40164 responses as proof that the user omitted the IP or configured another account.
- Read-only inspection found the frozen WeChat client bytecode matches current source and uses
  the expected HTTPS endpoint. IPv4-mapped IPv6 denotes the same reported IPv4 address. Prior error
  request identifiers encode contemporaneous timestamps, not a replayed old local error.
- The Mac has a system HTTP/HTTPS proxy. Credentialless proxy/direct checks both returned fresh
  WeChat missing-AppID errors. Two token-only checks using existing credentials then succeeded:
  system proxy at **07:39:56 UTC**, direct at **07:42:20 UTC**. Credentials and tokens were not
  logged or persisted. No images, drafts, research, email or App queue jobs were created.
- Current token access works, but the specific cause of the earlier 40164 responses is unresolved.
  Neither a proxy defect nor whitelist propagation delay is established. No speculative runtime
  fix was made. Historical App delivery remains unknown; token success is not draft acceptance.
  Diagnostic summary is retained in ignored `.build/wechat-network-20261020/diagnostic.json`.

#### Earlier Native WeChat Attempts: Blocked (2026-10-20)

- [x] Connected the saved cover/author from an earlier confirmed WeChat success to the development
  App; reused existing Keychain names, with metadata-only presence checks before execution.
  All schedules stayed paused and there was no pending work.
- [x] Operated the actual native status item, report button and WeChat confirmation sheet.
  Native Cancel left the queue and report unchanged. Then dispatched exactly one native creation
  confirmation, protected by a local one-confirmation guard in ignored acceptance evidence.
- **Blocked at this attempt:** the one new WeChat delivery job reached the token endpoint, which
  returned error **40164** (IP whitelist rejection). It stopped before
  image upload and draft submission; no draft request/result artifact was produced. The App
  conservatively records `delivery_unknown`; no retry or second confirmation was attempted.
- No new research or email job, no publish/broadcast, and no commit or push. Original draft,
  preview, daily Markdown and prior email result remained byte-identical. Evidence is retained in
  ignored `.build/wechat-native-20261020/`; the network address is not copied into public docs.
- A later single native attempt under fresh authorization succeeded and received user visual
  acceptance; see the checkpoint above. Native restart acceptance was subsequently completed on
  2026-10-21, separately from these earlier blocked attempts.
- A subsequent user-authorized single native attempt on the same date again returned **40164**
  at token acquisition. Cancel was rechecked, exactly one new WeChat job was admitted, and no
  image/draft submission or automatic retry followed. Original report/email artifacts were
  unchanged. Evidence is in ignored `.build/wechat-native-20261020-retry1/`. The user confirmed
  the IP was already listed; the cause of these earlier rejections remains unresolved.

#### App WeChat Entry: Offline Acceptance (2026-10-20)

- [x] Existing reports now expose WeChat status, Settings navigation, and explicit creation
  confirmation using the saved cover and author. Missing configuration or credential metadata
  blocks admission. Opening/rendering a report and dismissing confirmation do not create jobs.
- [x] Reused the serialized delivery queue, `retry_delivery` bridge and WeChat application service.
  The existing first-manual-email channel-record helper now covers both supported channels;
  missing records remain `notRequested`, not automatic pending work. No new pipeline, wire command,
  renderer, publishing client or runtime dependency was added.
- [x] Verified duplicate/unknown confirmations, changed cover or App-managed credential
  invalidation, busy admission, queue-write failure and crash recovery using offline substitutes.
  Email status remains independent. First-record and credential-change tests reproduced the
  missing behavior before their fixes. No real credential values were read or written.
- [x] The Python bridge test uses the real handler and application service with an offline client:
  title/summary come from `ArticleDraft`, cover/author from settings, and only draft creation is
  requested. The existing draft, preview and no-image publish HTML remain byte-identical.
- Sixteen English/light and Chinese/dark component captures are retained in ignored
  `.build/wechat-entry-20261020/`. These are offline layout evidence, not native popover clicking
  or real service acceptance. Real App draft creation and user visual acceptance were subsequently
  completed above. Cover upload, notifications, DMG and prior manual/resource gates remain open.
  No real research, draft, email, commit or push occurred in this offline slice.
- Checks passed: Python **856 passed / 2 skipped**; Swift **245 tests across 45 suites**, including
  ten WeChat entry tests and the explicitly enabled frozen workflow. Release build, bundle and
  deep/strict signing checks, Ruff, privacy and diff checks passed. Independent read-only review
  found no concrete issue. Production Python services and all channel renderers are unchanged.

#### Native Gmail Acceptance (2026-10-20)

- [x] Copied the already verified Gmail SMTP settings into the development App's typed
  configuration, reusing `email.smtp_password` in Keychain. Schedules remained paused with no
  enabled schedule or pending job. No password was copied into JSON or source files.
- [x] Imported the selected report's real prior CLI `email_send_result.json` into its email
  delivery status, with recipient/time validation, so native UI showed Sent / Send again before
  this acceptance. This was a one-time reconciliation of an existing success, not a fabricated job.
- [x] Exercised the actual staged App via native AX: Read report, Send again and the real
  sender/recipient confirmation sheet. During acceptance the App created exactly one new email
  delivery job, `77DFEBB5-3D8E-4E7F-AD05-B17BF0C19EE4`, which succeeded at **13:27 HKT** with six
  inline images to the configured Gmail self-recipient. The final automation guard observed that
  success and did not dispatch another confirmation. No new research job was created.
- [x] Verified native Sent status, restart persistence and Cancel on the real resend sheet;
  cancellation created no additional job. `article_draft.json`, `wechat.html` and `daily.md`
  remained byte-identical. Acceptance artifacts and scoped screenshots are retained in ignored
  `.build/email-native-20261020/`; no commit or push was performed.
- Found and reproduced stale busy UI after a completed send: the final admission counter release
  was ignored by observation. Made that existing counter observable; an actual SwiftUI-hosted
  offline regression failed before the one-line fix and passed afterward. The updated signed
  development App retained Sent state and no stale busy label on reopening. No extra SMTP send.
- [x] The recipient confirmed the native-App message arrived and its Chinese text and images
  render correctly. This acceptance is separate from the preceding CLI message.
- Recovered the original full Swift diagnostics: the reported two issues were two assertions in
  **one** test, `backToBackRequestsForSameReportRenderDespiteCancelledPreparation`. A real system
  memory-pressure event correctly released the reader during a test that expected it to remain
  loaded (`reader.memoryPressure`, then nil WebView). The cause was ambient-event coupling in
  the test, not two email failures or evidence of an email-sending regression.
- Loading/lifecycle tests now inject no external pressure source; the production default still
  observes system warning/critical events on the main queue. The separate explicit-pressure test
  checks release, cleared delegates, removed view and suppression of immediate same-report reload.
  All six reader lifecycle tests passed in five consecutive runs. The recovered original output
  and follow-up logs are retained in ignored `.build/email-native-20261020/`.
- Final checks: Python **855 passed / 2 skipped**; Swift **235 tests across 44 suites passed**,
  with the frozen-pipeline/restart test explicitly enabled and passed (not skipped). The first
  enabled attempt rejected an outdated offline engine's configuration (`ui_appearance`); rebuilding
  that test-only engine from current source resolved the mismatch without a compatibility patch.
  Frozen network-blocked pipeline, production dependency preflight, development App build,
  bundle/signature verification, Ruff, privacy scan and diff checks passed. Independent read-only
  review found no concrete issue. No additional real research or send was performed; the saved
  user queue remained at nine jobs and the three accepted report artifacts remained byte-identical.
- Reader resource and other unrelated manual gates remain open; deterministic tests do not
  replace real system-pressure, VoiceOver, multi-display or final beta acceptance.

#### App Email Entry: Offline Acceptance (2026-10-20)

- [x] Full report reader provides email status, next recipient, Settings navigation and a
  sender/recipient confirmation sheet. Opening a report or dismissing confirmation sends nothing.
  SMTP settings, serialized jobs, the bridge command and publisher are reused; no new wire command,
  SMTP client, research stage or channel renderer was added.
- [x] First manual email sends create only their missing channel record; existing WeChat state and
  report bytes are preserved. Active tasks block manual admission. Report/settings/history changes
  invalidate a previously opened confirmation, and repeated confirmation cannot create a second job.
- [x] Failure, unknown outcome and prior success have distinct retry/confirmation behavior.
  Confirmed unknown outcomes pass both existing acknowledgements required by queue/publisher.
  Crash recovery between queue and initial channel-record writes is idempotent. Neither case
  silently sends another copy. The read-only review findings were reproduced, fixed and retested.
- Offline checks: Python **855 passed / 2 skipped**; Swift reported **234 tests** across 44 suites
  passed, with the pre-existing conditional frozen-workflow test not enabled in this run.
  The 10 new Swift email tests cover first send, failures, uncertainty, stale confirmation,
  duplicate clicks, missing/denied metadata access, queue-write failure and restart recovery.
  The Python bridge test uses the real publisher with a fake SMTP transport to verify unresolved
  attempt protection and explicit resend. No real provider, search, SMTP or credential values used.
- English/light and Chinese/dark component snapshots were rendered and inspected for email
  controls and confirmation states (16 images in ignored `.build/email-entry-20261020/`).
  These are view-layout evidence, not physical-click or native-popover interaction acceptance.
- Ruff, privacy, diff, release build, bundle dependency and deep/strict signature checks passed.
  The refreshed development App passed offline engine preflight in **1.506 seconds**. Signing used
  the existing local identity; no new identity or credential permissions were installed.
- [x] Native confirmation/cancel interaction and one authorized real App SMTP send were verified
  in the follow-up above; the recipient confirmed Chinese text and images in the second message.
  WeChat final actions, cover upload, notifications, DMG and prior reader resource/manual gates
  remain separate. At the offline checkpoint no live send, commit or push was performed.

#### Reader Cycle Acceptance Attempt (2026-09-20)

- Tested commit `6a6cc2c` using current release objects in the existing isolated presentation
  harness. Its native status item opened the production popover and compact view; this is a
  test-entrypoint observation, not production startup or a completed reader workflow.
- **Blocked, 0/20 cycles:** the in-process accessibility tree did not expose the compact
  `Open workspace` button, although it is visible in the captured window. CG event posting
  was unavailable; a separate read-only System Events availability check was denied with
  Apple Events error `-1743`. No permissions were enabled and no control success was inferred.
- Evidence is retained in ignored `.build/task3a-visual/ede3e9eb45284d76a86c083b2d2ce46d/`
  (`acceptance.json`, compact-popover and status-item captures). The test App terminated;
  original and copied offline report artifacts remained byte-identical. No engine, real
  credential, model, search or delivery operation was invoked. Product code is unchanged.
- Reader load, weak-reference release, memory trend and final idle-resource gates were **not
  reached**. Do not reuse previous idle measurements as evidence for this attempt.
- The original user-assisted retry request is superseded for the bounded production-App
  reopen/dismiss resource loop by **Current App: Offline Resource And Lifecycle Check** above.
  The original broader interaction request was: open the report, dismiss with
  Escape/outside click, reopen from the status item and alternate compact/full mode for 20
  cycles. Record retained selection, Chinese text, image/formula/anchor rendering and any
  blank page. Couple the session with resource/reader-lifetime observations; manual clicks
  alone do not establish memory release. VoiceOver, multi-display and file-picker gates remain
  separate. Do not trigger Run Now, connection checks or delivery during this acceptance.

#### Pre-commit Regression Follow-up (2026-09-20)

- Separate public-source family deduplication from the expanded deep-reading retry pool. A
  previously listed high-ranked v1 must not hide a newly reportable v2 from a shallow report.
- Validate PDF crop response paths by their resolved, existing regular file within the allowed
  root. Accept macOS `/var` versus `/private/var` aliases; reject mismatched files, absent output,
  invalid paths and workspace symlinks. No renderer or historic artifact is rewritten.
- Offline acceptance passed: Python 853 passed / 2 skipped; Swift 224 passed with the frozen
  workflow explicitly enabled. The freshly frozen test engine produced a valid report with a
  native PDF crop; the App queue and startup loader preserved report and independent channel
  outcomes across restart. External network access was blocked; no real credentials or sends.
- Ruff, privacy, diff checks, bundle dependency verification and deep/strict signature checks
  passed. The development App was rebuilt using the existing local signing selection. A scoped
  read-only review found no actionable issue in the two fixes. This is not GUI acceptance.
- Native interaction, real service acceptance, and cross-version Keychain authorization remain
  open. These fixes do not expand Task 3A into Task 3B or authorize live service requests.

#### Keychain Signing Follow-up (2026-09-20)

- Initial inspection found ad-hoc, cdhash-based designated requirements. With explicit user
  approval, a local-only code-signing certificate and private key were created in login Keychain;
  trust is limited to the current user's code-signing policy. No real credential values or ACLs
  were accessed or changed. The development App and engine now use that certificate.
- Build tooling accepts a certificate fingerprint via `RESEARCH_RADAR_SIGNING_IDENTITY` or
  gitignored `packaging/macos/signing.local.json`; the CLI override takes precedence.
  Validate before replacing the App, sign inside-out with the same identity, and never silently
  fall back to ad-hoc after an explicit identity fails. No credentials or runtime protocol change.
- Certificate-backed App passed deep/strict signature verification and frozen offline preflight.
  A real two-version test with a disposable Keychain item had identical designated requirements
  but different executable hashes: the original read succeeded, the updated read failed with
  OSStatus -25293 with interaction disabled, and restoring the original succeeded again. The
  item's partition metadata contained the original `cdhash`, matching Apple's client-classification
  implementation. The disposable credential was removed after the test.
- Checks: 19 signer tests and the full Python suite passed (2 skipped); Ruff, privacy, bundle
  dependency and diff checks passed. Swift UI/runtime code did not change in this signing slice.
- [ ] Repeated authorization is **not resolved** by the local self-signed certificate. Evaluate
  Apple-issued signing separately before promising update-stable access; do not silently relax
  ACLs, install more identities, or change credential storage. The three real prompt items remain
  unidentified. This acceptance finding supersedes the earlier self-signing expectation.

#### Deep Eligibility and Result Follow-up (2026-09-20)

- Code contract: listing history is not deep-reading completion. Keep `seen` and
  `is_reportable_source` unchanged; apply relevance separately before deep selection. A seen
  paper remains eligible after listing only, unavailable full text, reading failure or zero
  publishable claims. Suppress only recorded successful deep reading with positive claims for
  the same family/version, preserving success across later outcomes and alias bridges without
  rewriting JSONL or guessing missing legacy evidence.
- History review fix: check `deep_read_succeeded` before status-based eligibility. A delayed v1
  outcome after v2 success may leave v2 labelled `version_update`; that label must not override
  v2's recorded success. Do not transfer v1 or unknown-version success to v2.
- Result contract: process completion is separate from `research_outcome.status` (`ready`,
  `no_new_content`, `incomplete`). Carry structured reasons through artifacts and the App;
  distinguish discovery, full-text, reading and evidence failures. Zero claims alone does not
  prove verifier rejection; missing legacy metadata does not establish a failure stage.
- Empty results do not automatically deliver: App admission requires positive deep-read and
  publishable-claim counts and a `ready` outcome when present, including restored pending jobs.
  Retain local attempt artifacts/diagnostics and the previous useful report. Legacy missing
  outcomes use recorded counts, not inferred success or failure reasons.
- Optional keys resolve once per task-owned GitHub/Semantic Scholar connector, including missing
  and denied values; repeated queries reuse the result, anonymous discovery remains available,
  and access failures emit redacted warnings. New tasks resolve afresh. Required Keychain reads
  remain explicit/retryable; do not globally cache denials or promise prompt-free native access.
- Offline checks (2026-09-20): Python 824 passed / 2 skipped; Swift 224 tests in 43 suites
  passed. Ruff, privacy scan, diff checks, signed bundle verification and frozen-engine preflight
  passed. Read-only review found and resolved a delayed-v1 history regression; the final Swift
  integration review found no actionable issue.
- [x] Verify result propagation, optional-key lifetime, empty-result normal/recovery delivery
  admission, same-day retries, localized explanations and actual concept matching with offline
  tests. No real provider, Keychain value or publisher was used for these checks.
- [x] Generate 24 isolated outcome snapshots (English/Chinese, light/dark, compact/full).
  Inspect representative empty, incomplete-with-retained-report and partial-ready screenshots.
  Evidence: `.build/task3a-visual/3529216578d6440f9fb2475c00c22d81/acceptance.json`.
  This fixture hosts production views, not the production startup or a real research/delivery run.
  The copied existing report artifacts remained byte-identical; the fixture App exited.
- [x] Append only `memory agent` and `memory agents` to the existing development topic's
  agent-context aliases using validated atomic configuration storage; preserve other settings.
- [ ] Manually verify native Keychain permission interactions, new-task re-resolution, localized
  result presentation, previous-report retention and no automatic delivery for empty/incomplete
  attempts. Physical UI and real services remain separate gates; this follow-up authorizes no
  live calls or sends and no Git stage/commit/push. Earlier checkpoint counts below are historical.

#### Codex and Schedule Recovery Follow-up (2026-09-20)

- Code: App/CLI defaults use `gpt-5.6-luna/xhigh`. App offers high/extra-high,
  preserves a valid executable path, and separates program discovery from connection checks.
  App startup atomically migrates only the old built-in Codex Terra/high verifier combination;
  custom routes and the selected DeepSeek verifier are preserved. Existing CLI YAML remains
  explicit configuration; do not silently rewrite users' files or installed launchd snapshots.
- Code: schedule faults block automatic refresh until an explicit recheck validates persisted
  state. Quit remains final. Home and settings share schedule status; saving a plan does not
  unpause all schedules. Catch-up applies only to today after its scheduled time, never yesterday.
- Offline checks: defaults/migration, selection persistence, failed saves, stale probe invalidation,
  redacted diagnostics, explicit recovery, corrupt state preservation, Quit and date boundaries.
- Live evidence: one earlier bundled-engine Luna/xhigh short probe succeeded in about 11 seconds.
  This is not a full-paper verifier test and does not reproduce the previously reported UI failure.
- Pending: real App selection/save/reopen/check acceptance and final visual approval. No additional
  model calls or deliveries are authorized by this follow-up. Keep changes uncommitted.
- Verification: Python 702 passed / 2 skipped; Swift 185 tests. The review's active-but-unarmed
  scheduler recovery finding was reproduced and fixed with a regression test. Native navigation
  automation remains blocked on Accessibility not exposing the compact expand control, so it
  does not establish successful settings clicks or reproduce the earlier Codex UI failure.

#### Historical Task 2 And Early Task 3A Summary

The following records describe the earlier pre-release checkpoint, not the current release status.
At that checkpoint, the macOS 26 Apple Silicon App was in a Draft PR, not a released replacement
for the CLI. The bundled engine, application services, queue, scheduling, and basic onboarding existed.
Task 2 had passed the frozen offline workflow and native App restart checks. A Swift fake-runner test
alone is not treated as proof that the frozen research engine can produce a report.

- Implemented: terminal recovery, unknown delivery protection, serialized engine access,
  atomic settings, editable multiple topics, persistent credential/settings entry points,
  optional cache limits, and an isolated `ResearchRadar-Dev` workspace.
- Offline acceptance: the production protocol, application service, pipeline, and renderer
  produced a loadable `ArticleDraft`, six publishable claims, a safe PDF crop, and a persistent
  report index with fake external inputs. A separate signed test App ran the scheduled workflow
  and reopened without duplicating jobs. No real model or delivery service was called.
- The deliberate fake WeChat failure remains `unknown`; independent fake email succeeds.
  This verifies recovery behavior, not a successful real WeChat or SMTP connection.
- Resource sample: approximately 49 MB App, 0.73-second first window, and 74 MB RSS at the end
  of five minutes with the basic window open. No idle descendants or residual groups after
  20 standalone engine check/cancel cycles. These cycles are not 20 native queue runs; the
  native frozen workflow was checked separately. Restricted `leaks` diagnostics are not a
  leak-free certification.
- Revised Task 3A is the current visual checkpoint. The anchored native-popover contract
  below is implemented as reported by the main agent, including mixed system typography,
  configuration admission, metadata-only Keychain presence, and Codex confirmation.
  Native visual acceptance remains IN PROGRESS. Stop for user visual approval before committing.
- Earlier popover checkpoint: 177 Swift tests and 696 Python tests passed (2 Python tests skipped),
  including Swift schedule-recovery coverage; Ruff, privacy, and diff checks passed. The latest
  staged, signed bundle passed frozen preflight in `0.829 s`. Both read-only-review P2 findings,
  same-report reopening and schedule rearming, were fixed.
- 24 actual anchored-popover captures cover English/Chinese and Light/Dark states. The main
  agent visually reviewed compact, full, and missing-configuration views with no overlap.
  A current compositor screenshot confirms backdrop blur, not merely alpha-isolated output.
- Full AX controls remain unavailable. The reader lost focus and dismissed before the cycle
  run: `0/20` completed, NOT accepted; no full-reader resource result is available.
- Independent final-release dismissed-idle sampling completed: `300.05 s`, 61 samples;
  RSS first/last/min/max `74,629,120 / 50,200,576 / 46,989,312 / 91,504,640` bytes
  (about 50 MB last, 47-92 MB range). Sampled `ps` CPU mean `1.03%`, max `16.8%`, includes
  an early transient and is not energy usage; app termination succeeded. This isolated offline-root
  snapshot does not cover production startup, research, or full-reader resources, and is not a
  zero-CPU or leak-free claim. Twenty reader cycles and full AX remain NOT passed.
- Earlier window-based Task 3A evidence recorded 688 Python tests (2 skipped) and 161 Swift tests.
  Native screenshot and reader-release evidence is available; full keyboard/VoiceOver,
  accessibility-display combinations and the settings navigation/edit-confirmation
  visual path still require manual acceptance. No real provider or delivery was invoked.
- Those earlier results do not establish acceptance of the revised popover or credential flow.
- Task 3B remains separate: cover upload, final delivery actions, notifications, DMG, and
  user-triggered real App research/WeChat/email acceptance. Existing CLI delivery validation
  and offline visual checks do not substitute for real App acceptance.

#### Revised Task 3A: Implemented, Visual Acceptance In Progress

- Implemented follow-up: App appearance (`system` / `light` / `dark`) and four-step first-run
  setup: language/appearance, research services, reviewed topic, check/start. Existing
  configurations default to system appearance; report HTML and research settings are unchanged.
- Connection checks distinguish model routes from a minimal Tavily search probe. They run
  only on explicit request and may use service credits. Saved keys are not connection proof;
  model/search checks do not validate WeChat or SMTP. New users can defer delivery/schedules.
- This follow-up uses offline verification; real first-run service acceptance and the earlier
  manual interaction gates remain open. No commit/push or Task 3B work at this checkpoint.
- Code verification: Python 747 passed / 2 skipped; Swift reported 208 tests across 42 suites
  passed, including one conditional frozen-workflow skip. Ruff, privacy, diff, bundle and
  ad-hoc signature checks passed. The separate frozen local preflight passed in 0.746 seconds;
  it did not make provider/search requests. The development App remains approximately 48 MiB.
- Read-only review found login-item saving could overwrite a concurrent appearance change,
  and non-Tavily configurations were incorrectly treated as failed Tavily checks. Both were
  reproduced and fixed. Disabled/non-Tavily search now shows not checked, not connection success.
- Native fixture snapshots completed a 16-layout Chinese/English and light/dark matrix before
  the final wording correction. Final-build recapture produced the first three Chinese/light
  pages, then lost popover focus; its matrix is NOT passed. Those pages were visually inspected,
  original report bytes remained unchanged, and test-App termination was confirmed. Final-build
  full visual coverage, real keyboard/VoiceOver and prior interaction gates remain pending.

- [x] Implement one native `NSPopover` anchored to the status item: compact `400 x 480 pt`,
  expanded `900 x 660 pt`, clamped to the current screen's available frame.
- Draft retention across outside click, Escape and compact/expanded changes is covered by the
  later **Unsaved Draft Retention** checkpoint. Background-job and broader accessibility claims
  remain limited to their separately recorded checks; dismissal is not cancellation or Quit.
- Sidebar and bounded Chinese/English keyboard acceptance are covered by the later **Keyboard
  Navigation** checkpoint, not an outstanding duplicate of this original visual checklist.
- [x] Confirm backdrop blur in current compositor output and review compact/full/missing-config
  layouts without overlap, as reported by the main agent. Native glass/materials must retain
  the no-opacity/custom-blur-hacks contract; Tuneful, Dato, and OpenUsage remain references,
  not runtime dependencies.
- [x] Use public system font APIs: proportional UI `13-14 pt`, headers `17-20 pt`, auxiliary
  labels at least `12 pt`, and system monospaced text for technical information only.
  No external fonts. English/Chinese and Light/Dark captures are available; full manual
  visual acceptance and accessibility-display checks remain pending.
- Native file-picker and bounded keyboard checks have later acceptance records. VoiceOver,
  multi-display and remaining accessibility-display checks are now explicitly deferred above.
- [x] Implement configuration admission and credential presence through metadata-only,
  noninteractive checks. Appearance,
  reopening, and settings navigation must not read secret values or prompt for Keychain
  access. Unavailable metadata is unknown/unavailable, not confirmed missing.
- [x] Clarify existing English/Chinese credential help: saved is not authorized or verified;
  Allow covers the current access, while Always Allow remembers the requester/item permission.
  Approve only a trusted ResearchRadar requester and the correct item. Different keys/jobs
  and ad-hoc rebuilds may prompt again; no broad ACL changes or prompt-free promise.
  Inline help is limited to three short sentences; repeat-prompt details remain in docs.
  Test Connections checks only the listed model routes, not SMTP or delivery.
- [ ] Manually verify native permission prompts and the revised help layout in both languages.
  Localized copy does not establish runtime authorization or close visual acceptance.
- [x] Declare UTF-8 in the App reader's HTML response without rewriting report files.
  A real WKWebView regression reproduces the former GB18030 decoding and verifies
  mixed Chinese/English text, local images, formulas, anchors, and unchanged HTML bytes.
- [x] Verify job-local credential caching through the production bridge and daily pipeline
  with offline external IO: successful reads are shared across model stages, new jobs
  read fresh values, and denied reads produce a redacted failure artifact and remain retryable.
  This does not verify native Keychain dialogs; isolated staged-engine authorization
  acceptance still requires user interaction and must not use real API credentials.
- Keep explicit live model/search checks separate from delivery checks, with scoped
  results. Appearance starts neither; development acceptance authorizes no live call or send.
- [x] Show autodetected Codex candidates for confirmation and provide an explicit
  run-configuration check. Do not launch Codex on appearance, silently switch verifier
  routes, or treat path detection as proof of working authentication/configuration.
- [ ] Complete native AX action inspection, visual checks, and revised cycle/resource evidence,
  then obtain user visual acceptance. Passing tests and frozen preflight do not close this gate.
- [x] Separate the latest failed research attempt from the last successful report and its
  counts. Show a confirmed research retry and scoped diagnostics; a channel failure does not
  invalidate research. Legacy terminal codes do not imply an observed failure stage.
- [x] Verify bounded transport recovery through the production bridge/daily path with offline
  external IO: one automatic retry, accurate source-gist terminal stage, one credential read,
  and cancellation without a second request. No real provider or publisher was used.
- [ ] Obtain user acceptance of the revised retry/diagnostics controls. Isolated native
  snapshots do not prove physical clicks, VoiceOver, multi-display or real service recovery.
  Final English/light failure captures were inspected; final Chinese/dark capture automation
  remains blocked by popover focus/anchor checks. Code gates: Python 724 passed / 2 skipped,
  Swift 195 passed; bundle, signature, Ruff, privacy and diff checks passed.

## LOTUS v3 Checkpoints (2026-11-06)

### Plain-Review Context And Failure Attribution Repaired (Offline)

Two confirmed pre-commit P2s were reproduced before changes. Plain/non-schema Verifier requests
omitted the prior assertion/evidence; Reader proposal errors were persisted as Verifier calls.
Both review paths now share the existing amendment-preservation instruction. Plain history is
bound by exact claim index/ID/source, enters the existing budget/cache identity, and does not
change the response format or evidence gate. Different prior assertions cannot share a plain
review cache hit just because their new sentence is identical; exact repeats still hit.

The existing amendment audit now records its actual failing stage/provider/model. Paper and
daily progress, run error and manifest use that same explicit route, retaining original
exception types/transport diagnostics. A subsequent Verifier error remains a Verifier error.
No wire stage/command, retry system, model default, App or real configuration was added/changed.

Eight new regression cases failed on the old behavior and pass after the repairs. Full Python:
2,533 passed, two existing opt-in frozen-engine cases skipped. Ruff, privacy, links, diff and
scoped independent read-only review passed. Current roadmap/Reader docs were shortened while
the prior snapshots below were retained. This is offline verification, not another real-model
or App acceptance. Original candidates/reports remain unchanged; no key read, service request,
delivery, packaging, staging, commit or push occurred.

These are archived roadmap and implementation snapshots, not current instructions or live-run
permission. Later checkpoints supersede earlier pending states, not their original failure
evidence. The later review found the plain-Verifier provenance and failure-attribution gaps;
their offline repairs are described in the current Reader contract.

### Roadmap Snapshot Before The Two P2 Repairs


Updated 2026-11-06. Source changes below are **unreleased**; the published v0.3.0b1
App/DMG has not been rebuilt with them.

- **Shared research implementation:** complete extracted Reader input with explicit capacity
  declarations; scoped schemas; exact source/table/method bindings; fact review, Chinese
  composition and final-language paragraph review. CLI and App use the same Python services.
- **Existing workspace:** native paper progress, cross-report ledger, saved-paper organization
  and typed relationship browsing remain available in unreleased source. Automatic/incremental
  organization and periodic consolidation are not implemented; see the dated feature sections below.
- **Latest real saved-material acceptance:** saved MemConflict and MemGuide extractions completed the same
  shared fact/write/final path. One authorized local writing/final revision per paper restored
  reviewed experimental settings and clarified source attribution. Total: six Codex starts,
  four DeepSeek HTTP requests, about 48 minutes elapsed. Both reports are usable for local
  reading with documented source conflicts and omissions, not independently proved facts.
- **Acceptance scope:** this was an isolated saved-material run with byte estimates treated
  as warnings. It did not rerun Reader, validate normal hard-budget CLI configuration,
  or establish packaged App end-to-end acceptance. Production defaults are unchanged;
  existing configurations need exact-model capacity declarations before complete-input work.
- **Normal CLI attempts (2026-11-06):** the first LOTUS v3 Reader run stopped on an evaluation
  reference error after about 9 minutes 17 seconds (one Codex start, no DeepSeek requests).
  Missing target diagnostics and discarded Reader attempt records were repaired offline;
  its lost answer remains unavailable, so the original reference failure is not resolved.
  A separately authorized recheck passed Reader and three fact/method batches, then stopped
  before Chinese writing because c8's threshold-equality coverage remained `needs_review`.
  Four Codex starts, no DeepSeek HTTP requests, about 13 minutes 32 seconds; no final report.
- **Numeric notation repair (offline):** shared anchor checking now recognizes spaced comma
  groups, explicit percentage ranges and equivalent literal metric cutoffs without borrowing
  metric indices as measured values. Saved c32/c48 become locally reviewable, not fact-approved;
  c35 still needs explicit BioDEX context. The saved c8 decision, method gate, prompts and
  evidence requirements are unchanged. Tests distinguish incomplete coverage from permission
  to approve or label the whole method false. Full Python: 2,441 passed, two opt-in frozen
  tests skipped; Ruff, privacy and diff checks passed. Original results are preserved. No new
  service call, credential read, App change or package update occurred for this repair.
- **Bounded fact amendments (offline):** the shared paper/daily paths can reconsider local
  eligibility and request one source-selected amendment per affected paper for required
  uncertain method/condition facts. Changed assertions and dependencies are rechecked;
  only exact unchanged approvals are reused, including validated original batch receipts.
  Explicit refutations, malformed output and unresolved amendments are not silently repaired
  or approved. Initial decisions and candidates stay in a separate private audit artifact.
  Editorial offline controls reach Chinese writing and final review, including minimized
  LOTUS c8/c35 with c32/c48. This is not a new real LOTUS report or packaged-App acceptance.
  Checks: 2,461 Python tests passed, two opt-in frozen-engine tests skipped; Ruff, privacy,
  diff and scoped independent read-only review passed. Original real results remain unchanged.
- **Saved-material completion attempt (2026-11-06, startup blocked):** original LOTUS PDF,
  full text, reading and receipts passed offline restoration checks. The single Codex launch
  exited during local App Server initialization with permission errors and an unwritable
  state database. The batch stopped after about 17 seconds: no amendment returned, zero
  DeepSeek HTTP requests, no writing/final review or Chinese report. Backend usage is unknown.
  This tests neither model quality nor the amended contract. Nine isolated runner controls
  and 63 focused shared tests passed; original materials remain unchanged. No retry occurred.
- **Normal-environment completion (2026-11-06, partial):** normal execution permissions fixed
  local Codex initialization without changing the runner or research logic. One amendment and
  two independent review batches completed in about 6 minutes 58 seconds (three Codex starts,
  zero DeepSeek HTTP). Twenty targets were reviewed and 42 unchanged receipts reused; facts
  with exact supporting receipts increased from 49 to 54, with no prior approval withdrawn.
  c8 remains uncertain because the original PDF's Algorithm 1 and prose disagree about the
  lower-threshold equality case; prior prose-only diagnosis was incomplete. The method gate
  stopped before writing, so no Chinese report or final-language acceptance is claimed.
  c21 still lacks selected FEVER context; c35 has incomplete source selection plus a local
  dataset/method-row classification issue. No extra amendment, rerun or whitelist was added.
  Nine isolated runner controls passed; original materials/shared source remained unchanged.
- **Source-conflict/context follow-up (offline):** existing fields and gates already support a
  separately reviewed, accurately attributed conflict account; no new conflict state or relaxed
  method check was needed. The amendment prompt now asks for both source descriptions and
  identifying task context, without adding unrelated results. Mapped-table caption/header role
  uncertainty uses the existing fresh candidate admission, not automatic approval; known rows,
  values, missing columns and missing identities remain strict. Real c21/c35 bad selections are
  still rejected; explicit editorial context controls pass local checks, not real factual review.
  Fifteen new regressions and scoped independent review covered source-conflict propagation and
  caption-masked wrong-row attribution. Full Python: 2,476 passed, two opt-in cases skipped;
  Ruff, privacy and diff passed. No model, credential, App or original-result change occurred.
- **Revised-contract real completion (2026-11-06, partial):** the new authorized attempt reused
  the latest reading and 54 bound facts. c8's attributed source conflict and c21's FEVER context
  passed independent review; facts reached 56 supported entries. Two Codex starts and one
  DeepSeek HTTP request took about 4 minutes 19 seconds. The writer returned 56 translations
  and 15 Chinese paragraphs, but local quantity checks rejected the correct `5.5 million` to
  `550 万` conversion. c35 separately hit a metric-cutoff representation error: the 10 in
  `and at 10 (RP@10)` was treated as an additional numeric value. No final review or public
  report followed; the Chinese candidate remains unapproved. No patch/retry or further paid
  request occurred. Forty-four offline checks, Ruff, privacy and diff passed; 178 protected
  files remained unchanged. Actual source-conflict improvement is confirmed, not end-to-end
  Chinese acceptance; per-metric experimental detail and exact final prose still need review.
- **Count-scale/cutoff repair (offline):** exact Decimal magnitude comparison accepts the saved
  `5.5 million = 550万` translation without sorting quantities or dropping known units, signs
  or qualifiers. Explicit matching repeated metric annotations identify coordinated cutoffs,
  not measured scores. Forty-nine new regressions cover positive and negative cases, including
  the shared Chinese composition entry. A saved-answer replay retains all 56 translations and
  15 original Chinese paragraphs/support IDs; all 60 protected saved files remain unchanged.
  c35's numeric mismatch is resolved, but its complete anchor check still rejects BioDEX's
  table-role/selection context. No new fact/final approval is claimed or manufactured. The
  original Chinese candidate is preserved; no live call, key access or App update occurred.
  Full Python: 2,525 passed, two existing opt-in frozen-engine tests skipped; Ruff, privacy,
  diff and scoped read-only review passed. Deferred manual App checks are unchanged.
- **Saved LOTUS Chinese final review (real, 2026-11-06):** the existing 56 translations and
  15 paragraphs completed shared final-publication review unchanged. Five planned Codex
  `gpt-6-luna/xhigh` launches took about 12 minutes 8 seconds; all 71 target decisions and the
  final method/context-coverage checks passed. No Reader/Writer rerun, direct HTTP request,
  API-key backend access, retry launch, search, model switch or delivery occurred. Existing
  Codex login was used; internal requests, serving weights, usage and cost remain unknown.
  All locked source and original material fingerprints remained unchanged. The private final
  report and before/after comparison are local artifacts, not new checked-in reports or a Release.
  c35 remains unapproved: original PDF inspection confirms its four values but exposes a
  wrapped-label table-input/role limitation and misleading BioDEX rejection, not invented scores.
  The report is useful for reading methods/conditions, not a complete per-metric benchmark review.
  This final-only acceptance does not establish a fresh same-version normal CLI or App full run.
  Closeout: 12 isolated runner controls and 49 quantity/cutoff controls passed; full Python
  2,525 passed with two existing opt-in cases skipped. Ruff, privacy, diff and local HTML checks
  passed; all 207 locked files still matched after export. No extra model call followed.
- **Remaining research limits:** selected method facts are not an exhaustive workflow; two
  depth/entity exclusions remain; original tables/definitions can conflict. Keep uncertainty
  and omitted material visible rather than inventing reconciliation or promising all-model quality.
- **App manual checks remain deferred:** VoiceOver, multiple displays, accessibility appearance
  settings, and help dismissal/focus are not replaced by offline tests.
- **Closeout verification:** 2,395 Python tests passed; two opt-in frozen-engine cases also passed
  when explicitly enabled (nine-test suite). Swift passed 408 tests in 75 suites, including
  frozen workflow, ledger, saved report decoding and configuration export. Privacy, Ruff,
  changed-document links and diff checks passed; both latest report HTML hashes are unchanged.
  Review fixed selected-source position loss, invalid-response cache reuse, missing failure audits,
  and inconsistent budget admission/decoding. No real services were called during closeout.
- **Follow-up repairs (offline):** legacy translation validates required content before caching
  and rechecks old hits; malformed, missing, changed-ID or quantity-invalid replies are not reused
  as successes. The source App exposes the Chinese writer's existing exact-model budget and
  checks it for the requested/scheduled Chinese topic, without blocking English or local routes.
  No model defaults, capacity requirements or evidence thresholds were added. These repairs
  have not been packaged or manually accepted; prior deferred interaction checks remain open.
  Follow-up checks: 2,403 Python tests passed (two opt-in cases initially skipped), followed by
  nine passing frozen-engine tests with those cases enabled on a freshly built test-only engine.
  Swift passed 410 tests in 75 suites, including frozen workflow, ledger, saved Chinese report
  decoding, configuration export and mixed-language budget admission. Ruff, privacy, diff and
  independent read-only review passed. The earlier permission/clipboard-limited attempt remains
  a failed attempt; its 128 logged temporary directories were later moved to Trash with explicit
  authorization. The successful offline rerun required no additional product-code change.
- **Next:** the saved LOTUS Chinese report has completed real final-language review. Read the
  report and review cumulative unreleased changes before closeout; another identical paid run
  is not the next gate. Keep c35's remaining table-input limitation separate from the completed
  report and do not add it as an approved fact. A future table repair must establish literal
  row/column ownership, not guess from dataset names or neighbouring captions. Same-version
  normal CLI end-to-end acceptance and packaged-App acceptance remain separate open scopes.
  Do not patch model output or weaken evidence rules to pass either LOTUS attempt.
  No new real run, packaging, automatic model choice or delivery is authorized by this roadmap;
  manual App checks remain deferred.

See [current report quality and checks](chinese-publication.md),
[input contract](reader-input-evidence.md) and [Reader output boundaries](reader-output-reliability.md).
Earlier failures, repairs, measurement counts and App checkpoints are preserved in the
[dated acceptance history](acceptance-history.md), not repeated as current blockers.


### Detailed Reader Reliability Checkpoints

#### Bounded Fact Amendments Before Chinese Composition (Offline)

The shared single-paper and daily paths now offer one amendment pass per affected paper
after fact review and before Chinese writing. This is a new bounded model workflow, not a
claim that another parser bug caused c8. Installed Apps and the real LOTUS results are unchanged.

Only explicit factual units referenced by the method or evaluation-condition index are
eligible. The current local checks first reconsider unreviewed local rejections, so corrected
numeric notation can reach factual review without rewriting a valid extraction. An explicit
negative model decision is not retried. Unchanged approved facts need no amendment call.

For remaining eligible uncertainty, the existing Reader route receives the complete source
with its offered source IDs and the exact target IDs, text and feedback. It may minimally
clarify the same assertion or select supporting blocks from that source. It cannot change
the paper, IDs, claim kinds, method roles, edges or task scope. It may decline instead of
inventing a qualifier. Output is scoped schema when supported, strictly validated JSON on
other existing adapters, with no JSON repair request. All target IDs must occur exactly once;
missing/foreign/duplicate IDs or invalid source selections fail closed. Request and schema
remain subject to the existing complete-input budget before any provider/cache access.

Accepted candidates still pass the existing local evidence checks. A fresh, source-bound
table-semantic ambiguity remains eligible for its existing explicit Verifier admission; it
is neither automatically approved nor discarded simply because local semantic review is
still needed. A no-op or declined amendment does not trigger another review for that unit.
The one-pass marker prevents a returned attempt from entering an automatic amendment loop.

The existing Verifier rechecks changed assertions and dependencies. Its targets also carry
`revision_of`, so it can check preserved meaning and necessary qualifications against the
previous assertion, rather than approve a conveniently shortened replacement. This amendment
instruction is sent only for amended targets; normal review requests and their budgets are
unchanged. Exact fact bindings include amendment provenance. Changed text, evidence or
dependencies cannot retain an old approval.

Reuse requires unchanged complete source hashes and original target-bound receipts. Batched
and previously assembled receipts are rebuilt from their constituent originals and validated
for exact target coverage, disjointness, evidence bindings and normalized decisions; the merged
status list is not trusted. An assembled receipt cannot pretend to be a fresh model response.
Plain legacy feedback is not reused as an exact approval: it requires a new complete review.
This preserves provenance, not independent proof that a model decision is scientifically true.

`fact_revision.json` retains the initial claims, readings and review, source fingerprints,
offered targets, candidate selections, bounded redacted explanations, local rejection reasons
and attempt status. It is also saved when proposal/review fails. Existing result files from
earlier runs are not changed. `reviewed` denotes completion of the review step, not approval
of every fact: remaining uncertainty still blocks writing wherever the existing contract
requires that fact. The same Chinese writer and final-language review remain mandatory.

Offline controls reach Chinese output through the real single-paper pipeline for both a
MemConflict method amendment and minimized LOTUS c8/c35 amendments with c32/c48 conditions.
These are declared editorial proposals, writing and model-decision doubles, not new live
reading-quality measurements or a complete LOTUS report. The original three-batch LOTUS
receipt was also revalidated read-only: 57 targets, 55 supported raw decisions, without
reusing the uncertain c8 fact. A supported raw relation still needs approved endpoints.

The per-paper extra cost is at most one logical Reader amendment call, followed by the
existing dynamically batched review of pending targets; a non-schema Verifier cannot reuse
the old approvals and therefore reviews the complete eligible set. Existing provider-level
transport behavior still applies; this is not an exact HTTP-count or monetary cap. Chinese
writing and final review add their normal calls. Any real acceptance needs a separately
confirmed whole-run budget. No real service, credential access, App update or delivery was
performed in this offline implementation.

Validation: 2,461 Python tests passed; two opt-in frozen-engine tests remained skipped.
Ruff, privacy, diff and a scoped independent read-only review passed. The review reproduced
and led to regressions for assembled-receipt reuse and premature rejection of a reviewable
table amendment; both were fixed and rechecked. Failure-persistence integration verifies
that an amendment error retains the initial review and produces no public report. No App
or frozen engine was rebuilt, and deferred manual acceptance is unchanged.

##### Saved-Material Completion Attempt: Startup Blocked (2026-11-06)

The separately authorized one-pass completion used the real saved LOTUS reading and original
fact receipts, not the editorial controls. PDF/text hashes and lossless saved-record restoration
passed offline checks. The shared amendment selector offered six existing required gaps,
including c8 and c35, in one request. No second extraction or search was attempted.

One Codex process started, then exited during local initialization: its diagnostics reported
an unwritable state database and `failed to initialize in-process app-server client:
Operation not permitted`. The isolated batch stopped after about 17 seconds, with no returned
amendment, no DeepSeek HTTP request and no final Chinese report. This is a local execution
environment failure, not evidence of an incorrect model answer or failed evidence review.
Backend request count, token usage and cost were not obtained; they are not reported as zero.

The runner was not restarted or moved to another environment after this failure. Original
research materials and source fingerprints remained unchanged during execution. Nine offline
runner controls and 63 focused shared tests passed; Ruff, privacy and diff checks passed.
The amendment workflow therefore remains live-unaccepted. A further authorized attempt should
use the previously working execution environment, without changing the paper contract, model
route or evidence threshold merely to address this launch permission failure. App acceptance
and deferred manual checks remain unchanged.

##### Normal-Environment Completion Attempt (2026-11-06)

A separately authorized batch reused the same real LOTUS reading and original receipts,
with an identical isolated runner but normal execution permissions and the minimal login
environment. Codex initialized and returned actual answers; no research code, prompt, schema,
global settings or real research configuration was changed to solve the launch failure.

The batch took about 6 minutes 58 seconds: three Codex starts (one amendment and two fact/method
review batches), no DeepSeek HTTP request, no final-language review and no Chinese report.
Twenty targets were newly reviewed in batches of 18 and two; 42 exact original target receipts
were reused. Independently supported facts increased from 49 to 54, restoring c20, c32, c34,
c42 and c48 without withdrawing an old supported fact. These counts are not a quality score.

The remaining method blocker is a verified source conflict, not another startup or JSON error.
Original PDF page 5, Algorithm 1, routes a score equal to the lower threshold to the oracle
when the lower threshold is below the upper one. Page 6 prose says scores at or below the
lower threshold fail. The amendment repeated the prose without noting the disagreement;
the Verifier retained `needs_review`. Earlier diagnosis based only on the prose was incomplete.
The existing mandatory-method gate stopped composition before any writer request. A future
qualified account should preserve the method and explicitly attribute the conflicting boundary
descriptions; neither deleting the gate nor silently choosing a side establishes correctness.

Two other candidates remain unavailable: c21 selected blocks that omitted the FEVER name;
c35 added table values while still omitting the BioDEX name from its selected blocks, and
the local table checker also treated BioDEX as a method-row entity. The latter is a concrete
role-classification issue, but correcting it alone would not prove the whole candidate valid.
No dataset whitelist, inferred citation or extra model request was introduced in this batch.

Nine isolated runner controls passed in this attempt. Original material and shared source
fingerprints were unchanged. Earlier failures remain recorded, no second amendment or rerun
occurred, and App/manual acceptance remains deferred. Backend model/usage/cost are unknown.

##### Source-Conflict and Table-Role Follow-Up (Offline, 2026-11-06)

Further replay corrected an overbroad diagnosis: the existing claim text, multiple source
anchors, method review and Chinese final-review path already represent an accurately attributed
account of conflicting source descriptions. The new production-entry control passed before any
publication-gate change. No new conflict state, schema, pipeline or weaker method gate is needed.
The saved live c8 remains uncertain; the follow-up does not manufacture a fresh model approval.

The bounded amendment prompt now asks for both descriptions and their source selections when
the full source disagrees, preserving the shared method rather than choosing an allegedly
definitive boundary. It also asks for identifying task context and prohibits adding unrelated
result values merely to repair missing context. The existing Verifier instruction about
accurately attributed discrepancies now covers source statements rather than measurements
alone. Every proposed account still requires independently bound fact/method decisions and
final-language review. Prompt clarity is not proof a real model will follow it.

An independent code issue was reproduced with BioDEX and another previously unknown caption
name: spelling-based method detection treated a name present in table scope as a missing row.
For tables with an existing literal column mapping, a caption/header-only entity can now receive
the existing fresh `table_semantics` candidate marker. It is not locally publishable; only an
explicit independent target decision can support it. Missing column mappings, missing identity,
wrong values and wrong selected rows remain blocking. Known row labels in the matched table's
literal context take precedence over caption ambiguity; captions never select replacement rows.
No benchmark-name whitelist was added, and row/column extraction itself was not rewritten.

Real saved c21/c35 candidates still fail their original incomplete selections. Separate editorial
controls demonstrate the minimal remedy: select the identifying FEVER context for c21; retain
c35's original metric-only assertion with explicit BioDEX context, rather than add table values.
They pass local checks without altering the original artifacts, but have no new factual approval.
This distinguishes model source-selection quality from a deterministic role-checking defect.

Fifteen positive/negative regressions cover qualified conflict prose reaching the shared paper
entry and renderer, continued blocking after uncertain fact/final decisions, table scope roles,
missing models/columns and known wrong-row attribution. The `one_side` editorial control tests
propagation of an explicit refusal, not automatic discovery of omitted evidence. Initial broader
admission exposed the existing MemGuide missing-layout regression; the fix was narrowed rather
than relaxing that test. Scoped independent review reproduced a caption-masked wrong-row case;
its negative regression failed before the correction and passed afterward.

Validation: 2,476 Python tests passed, two opt-in frozen-engine cases skipped. Ruff, privacy and
diff checks passed. No model/provider call, credential read, App/build change, delivery, commit
or push occurred in this follow-up. The real LOTUS Chinese report and real-model behavior under
the revised prompt remain unaccepted; manual App checks remain deferred.

##### Revised-Contract Real Completion: Writer Returned, Local Check Blocked (2026-11-06)

A separately authorized new attempt restored the latest real reading, source and 54 exact
fact approvals without changing them. It preserved the prior amendment audit separately,
offered only c8/c21/c35 to one amendment call, and used the revised shared paths. Codex
`gpt-6-luna/xhigh` completed the amendment and one ten-target fact/method batch, reusing 53
unchanged target receipts. c8's attributed prose/algorithm disagreement and c21's FEVER
context were explicitly supported; the fact ledger reached 56 supported entries.

DeepSeek `deepseek-flash` returned complete JSON with 56 fact translations and 15 Chinese
paragraphs, with `stop` and the same reported model label. The request retained thinking/high,
streaming and `max_tokens=131072`, with no JSON repair or disconnect retry. Composition then
stopped locally before final review. Total: two Codex starts, one HTTP request, about 4 minutes
19 seconds. There is an unapproved Chinese candidate, not a final accepted report.

Offline replay of all 56 translations identified one quantity/prefix failure: c19 translated
`5.5 million` Wikipedia articles as `550 万`, preserving its prefix. These are exactly equal,
but the lexical checker records `5.5/million` versus `550/no unit` and rejects it. The failure
is a deterministic representation limitation, not a changed article count. The saved generic
error remains intact; no post-failure patch or extra request was used to convert it to success.

c35 was also rejected locally before review. Its candidate includes `rank-precision at 5
(RP@5) and at 10 (RP@10)` plus four table values present in the selected source. The matcher
reads `and at 10` as a possible metric phrase, leaves the 10 as an unbound numeric value and
requires a non-cutoff occurrence of 10 in the source. The other table values are not missing.
This is distinct from the model's unnecessary addition of table results during context repair;
neither issue authorizes automatic factual approval or guessed citation/value mappings.

Manual candidate reading found coherent method descriptions and useful experimental settings,
but not final acceptance: the Chinese conflict paragraph identifies disagreement while leaving
the prose-side rejection rule implicit; BioDEX metric detail remains absent, and attributed
author-level comparison claims are not a substitute for per-metric table analysis. No final
paragraph decisions were obtained, so none of these observations is a new public approval.

Forty-four offline loader/guard/shared checks passed; Ruff, privacy and diff passed. All 178
protected materials/source files were unchanged. No Reader rerun, search, extra probe, model
switch, App/configuration change, delivery, commit or push occurred. Backend weights, Codex
internal requests, token usage and costs remain unknown. Further quantity-check repairs and
any final review require a separate task/authorization; this stopped batch was not restarted.

##### Exact Count Scales and Coordinated Cutoffs (Offline, 2026-11-06)

Two deterministic false rejections from the stopped batch are repaired in shared Python,
without changing Reader/Writer prompts, model routes, evidence requirements or App code.

The localization guard compares count magnitudes exactly with Decimal exponents: `5.5 million`
and `550万` describe the same count. Quantities remain in source order, with their comparison,
approximation, explicit sign and recognized physical units. This is not number sorting or a
physical-unit conversion system. Existing aliases remain available; the unit registry also
distinguishes Chinese metre/gram/kilogram labels from count-scale prefixes. Long decimals do
not pass through floating point or rounded Decimal multiplication. Incorrect scales, changed
units, reordered quantities and changed parameter/reference identities remain guarded.

The anchor numeric projection recognizes the literal coordinated form `(RP@5) and at 10
(RP@10)` only when both annotations explicitly name the same metric and the repeated cutoff
matches. No metric alias is inferred. A wrong/missing annotation or a score of `10` cannot borrow
evidence from `RP@10`; row attribution and independent factual review remain separate gates.
Stored candidate prose, quotes and source bindings are not rewritten by this projection.

A blocked-network/credential replay used the actual saved writer answer, not newly generated
prose: all 56 translations pass quantity checks, and the shared composition parser retains all
15 Chinese paragraphs and their support IDs unchanged. This restores candidate preparation,
not final-language approval. The original 60 files across the three saved material/result
directories remain byte-identical. The replay is private and excluded from source control.

For c35, both literal selected quotes and their individually resolved full-source contexts now
pass the numeric check. Full anchor checking still rejects the candidate with `table anchor row
missing method entity: BioDEX`. This remaining table-role/selection gate is not bypassed here;
c35 receives no new approval. There was no new Verifier decision or final accepted LOTUS report.

Forty-nine positive/negative regressions include the minimized real c19/c35 failures, exact
magnitudes, long decimals, signs, units, ordering, metric identity and the shared Chinese
composition entry. Read-only review found scale parsing could lose a Chinese physical-unit
suffix and Decimal comparison could lose negative zero's explicit sign. Both were reproduced,
corrected and regression-tested before closeout. No model request, credential read, Reader or
Writer rerun, App/configuration change, delivery, packaging, commit or push occurred.

Closeout: 2,525 Python tests passed, with two existing opt-in frozen-engine tests skipped.
Ruff, privacy and diff checks passed. The reviewer rechecked the reported cases and matching-unit
positives after correction. No Swift/App or real-model acceptance is claimed for this slice.

##### Original Chinese Candidate: Real Final Review Completed (2026-11-06)

The separately authorized final-only run reused the saved 56 fact translations and 15 Chinese
paragraphs, without Reader, amendment or Writer calls. It used the shared final-publication path
and the existing Codex executable, requested `gpt-6-luna/xhigh`, disabled the local model cache,
and sent five preplanned structured review batches. There was no extra launch, JSON repair,
model switch, search, DeepSeek/NVIDIA request or delivery. Total: five Codex starts and about
12 minutes 8 seconds; the run's credential backend and direct HTTP count were both zero.
Codex used its existing login. Internal CLI requests, server weights, usage and cost remain
unknown; five launches is not a claim of five backend billable requests.

Production planning covered all 71 unique targets: 56 translated facts and 15 exact final-language
paragraphs. The dynamic schema was v4 target/evidence review: these targets had no v5 comparison
units. No static schema or model answer was substituted. All returned explicit supported
decisions, and the shared source-binding, fact-receipt, method and required-context coverage
checks passed. The report retained all 15 paragraphs and their support IDs without rewriting
them. The source/configuration/executable and saved materials matched the locked fingerprints
at completion. The original Chinese candidate, earlier failures and original reports are intact.

This establishes real final-language acceptance of that saved candidate, not a fresh Reader run,
normal CLI end-to-end acceptance on one version, packaged-App acceptance, or independent
reproduction of the paper's results. Per-request byte estimates remained operator-declared
planning bounds, not measured server context capacity. No production code or real configuration
was changed during this final-only task.

Manual inspection of original PDF page 9 also clarified c35's remaining rejection. Its four
proposed values are literal Table 3 values, and BioDEX is explicitly selected. The positioned
extractor cannot establish a complete cell grid for the wrapped-label layout; linear context
then collects a preceding row fragment as headers and the following Table 4 caption. Therefore
the `missing method entity: BioDEX` diagnostic is misleading. This is a table-input/role-check
limitation, not proof of fabricated scores or an unreadable original PDF. It was not patched
with a dataset whitelist, guessed columns or a new approval: c35 remains outside public facts.

The resulting report explains filter/join/group-by/top-k mechanisms and preserves key datasets,
model settings, sample sizes, evaluation conditions and source conflicts. It remains limited:
BioDEX per-metric comparisons are not supplied by c35, the paper's attributed broad superiority
claim is not an independent per-metric win, and some prose is still mechanical. The original
Table 3 has LOTUS Join + Rank RP@5 above DocETL Join + Rank but RP@10 below it. The filter section
flags the prose/algorithm equality disagreement, but could explain the prose-side rule more
directly. These are quality qualifications, not a reason to rewrite already reviewed text
silently or start another paid run.

Twelve offline runner controls covered exact requests, five-launch limits, deadline/reaping,
forbidden repair paths and failure-before-rendering; the 49 quantity/cutoff regressions also
passed. Local HTML/Markdown reports, the unchanged original candidate, section-by-section
comparison and detailed private diagnostics were saved outside source control. No App/DMG,
Release, staging, commit or push change is included. Deferred manual App checks remain open.
Closeout checks: 2,525 Python tests passed, two existing opt-in frozen-engine cases skipped;
Ruff, privacy and diff checks passed. Local HTML checks confirmed all 15 original paragraphs,
valid comparison links, UTF-8 text and no remotely loaded scripts/styles/images. All 207 locked
files still matched after export. No extra model request was made for these checks.

#### LOTUS v3 Numeric Notation and Method Review (2026-11-06)

The separately authorized recheck passed Reader parsing and three fact/method review batches,
then stopped before Chinese writing. Total: four Codex starts, zero DeepSeek HTTP requests,
about 13 minutes 32 seconds. Its saved results and original PDF remain unchanged. This is
not final Chinese report acceptance, and the earlier lost Reader answer remains unresolved.

Offline replay confirmed three lexical mismatches in the shared anchor checker:

- PDF text `65, 000` was split into `65` and `000`, rejecting the correctly extracted 65,000.
- `rank-precision at 5` and `rank-precision@5` were not treated as the same metric cutoff.
- The explicit range `16 - 32%` did not retain the percent unit for its first endpoint.

The checker now recognizes horizontally spaced three-digit comma groups and the shared unit
of an explicit two-ended percentage range. It does not join arbitrary spaces, newlines or
malformed groups, or copy units across a list or mixed units. Metric cutoffs remain bound to
their literal metric names and indices, separately from measured values. An explicit `@`
notation establishes which name has a cutoff; its matching `at` spelling is equivalent, not
an inferred abbreviation or a metric allowlist. A cutoff cannot substantiate an experiment
score. Existing retrieval-set handling keeps comma-separated members separate from thousands.
No original quotation, claim text, table cell, review receipt or model instruction is rewritten.

The original full extracted source and saved Reader assertions give this local-only comparison:

| Target | Before | After this repair |
| --- | --- | --- |
| c32: BioDEX corpus and label counts | Rejected as missing numbers | Exact original evidence matches; still needs factual review |
| c35: rank-precision cutoffs | Rejected as missing numbers | Numeric notation matches, but the original selected quote still lacks BioDEX identity |
| c48: execution-time reduction range | Rejected as missing numbers | Exact original evidence matches; still needs factual review |

The c35 positive control supplies another explicit, same-paper quotation naming BioDEX;
the product does not silently attach that context. Tests retain the original single-quote
failure. Numeric matching is only a local prerequisite, not model verification, comparison
approval or permission to reuse an old receipt for a changed target.

##### What the c8 Decision Does and Does Not Establish

The source explicitly includes equality at the filter thresholds. The Reader says "above"
and "below" without specifying equality. This is incomplete boundary coverage, not an
explicit claim that equality must be handled oppositely. The saved Verifier decision is
`needs_review`, not `unsupported`; it identifies this omission. The complete boundary is in
the selected source quote, so this is not lost input, an invalid ID or number parsing.

Whether that level of detail must appear in a high-level summary is a review-scope question;
it cannot be settled by treating a missing detail as a proven factual inversion. Nor does
this justify programmatically approving the operation. The existing method contract requires
available reviewed operations before composition, so this saved candidate still stops there.
The relation into c8 also remains unavailable because its endpoint is not approved, rather
than because a neighbouring model reason was assigned to the wrong target.

No c8 exception, automatic inequality insertion, status promotion, prompt change or weaker
publication requirement was added. An offline regression preserves its saved text, evidence
and uncertain review decision through local anchor checking, and keeps composition blocked.
This test checks our program's handling of a decision, not the accuracy of a new model review.

Validation: the new minimized public-source fixture and 28 offline cases cover the observed
forms, changed values/units/cutoffs, malformed groups, explicit source context and preservation
of c8's decision. Eleven tests failed before implementation; all now pass. Full Python:
2,441 passed, two opt-in frozen-engine tests skipped. Existing retrieval and table regressions,
Ruff, privacy and diff checks passed. No model call, credential read, App change or report
rewrite was performed. A reliable final Chinese report has not been produced by this repair.

#### LOTUS v3 Evaluation Reference Failure (2026-11-06)

One separately authorized normal-CLI run used Codex `gpt-6-luna/xhigh` for the Reader
on arXiv `2407.11418v3`. It stopped after about 9 minutes 17 seconds, with one Codex
start and no DeepSeek requests. The Reader returned JSON that reached the local evaluation
reference check; no fact/method review, Chinese writing or final review ran. No final report
was generated. This was not an observed timeout or context-capacity rejection.

The check requires evaluation references to name existing `fact` claims with nonempty
evidence. Its original message combined two failures without identifying the dimension or
claim ID. Reader parsing attached a bounded, redacted attempt record to the exception, but
the single-paper failure path saved attempts only for input-budget exceptions. These are
confirmed diagnostic defects in our code, not evidence that the model is incapable.

The diagnostic now identifies the evaluation dimension and reference index, a redacted and
bounded claim ID and kind, and the parsed evidence count. The shared failed-run writer saves
existing attached Reader attempts, including the input audit and existing redacted response
excerpt (up to 800 characters plus an ellipsis). It does not add full-answer, reasoning or
credential capture. Input-budget failure records use that same persistence path.

Offline regressions exercise real source-selection parsing and the single-paper pipeline:
valid factual references retain their identity and source text; nonfacts and missing evidence
remain rejected. A schema-capable offline provider is called once on failure; Verifier and
writer are not called, and no public report is written. Diagnostic fields and excerpts are
bounded and redacted. No prompt, schema, semantic acceptance rule or retry policy changed.

The lost LOTUS output cannot be reconstructed from its saved generic error. The new fixtures
are synthetic branch reproductions, not the recovered live answer. Whether that answer had
a nonfact reference, absent evidence or another upstream cause remains unknown; the repair
does not establish model fault, fix reading quality or complete CLI acceptance. No additional
real request, credential access, App update or report rewrite was performed for this repair.

Validation: 2,413 Python tests passed; the two opt-in frozen-engine tests remained skipped.
Ruff, privacy and diff checks passed. The first full run caught an empty input-budget attempt
file regression from centralizing persistence; the fix preserves empty attempt lists too.
Three privacy tests also required rerunning outside the ignored build directory, where their
fixtures had been skipped by design. No privacy-scanner or evidence-policy change was made.


## Earlier Research And App Checkpoints

- **Shared Chinese report pair completed (2026-11-06, local reading with caveats):**
  explicitly authorized continuation reused the exact MemConflict fact request/decisions
  and Chinese candidate, then completed its final review and MemGuide's fact/write/final
  stages. Each paper used one approved local writing/final revision: MemConflict gained
  its reviewed main-setting paragraph; MemGuide removed an internal grid diagnostic and
  narrowed AutoTOD/A.I.C. attribution. Only experiment prose changed; fact translations
  and other sections stayed identical. Final outputs: MemConflict 68 facts/22 paragraphs,
  no fallback; MemGuide 60/18 with one noncore verified-fact fallback. No paragraphs were
  withdrawn. Original counters/deadline were retained: cumulative six Codex starts and
  four HTTP requests, about 33.4 minutes of stages and 47.9 minutes elapsed including
  repair/waiting. No additional probes, retries, Reader, search or delivery. These are
  saved-material shared-path reports, not normal CLI/fresh Reader or App E2E acceptance.
  Source spot checks retain key conditions and mixed findings; source-definition conflicts,
  Table 4's simplified baseline, pre-model c46/c4 filtering and minor writing issues
  remain documented. Current backend identity/actual token cost are not established.
  Checks: 44 isolated/scope guards; latest full shared-source regression 2,344 passed,
  two opt-in skips; Ruff/privacy/diff passed. Originals, real config and App retained;
  no packages, Release, staging, commit or push. See
  [current delivery and limits](chinese-publication.md#current-acceptance-and-request-boundaries).

- **Earlier paragraph false-rejection checkpoint (2026-11-06, stopped then continued):** one
  MemConflict Codex factual/method request completed (84 targets), followed by one
  DeepSeek writer request returning normal `stop`, 68 translations and 21 paragraphs.
  Composition blocked a coherent LLM-matching/human-verification/metric paragraph solely
  because c12/c39/c19 span method and measurement indices. All three facts were supported;
  this is a shared composition-design defect, not a model or capacity failure. Removed
  the cross-index hard rejection and mandatory splitting instruction offline, preserving
  exact-ID, quantity, coverage and final-publication gates. The identical saved request
  payload, factual decisions and raw writer answer now replay through parsing without
  creating final approvals. The candidate was then unreviewed, with main settings/backend
  less explicit than in the previous report. At that checkpoint MemGuide and final review
  had not started, and the pair stopped at one Codex/one HTTP, about 391 seconds. The
  separately authorized continuation above supersedes that delivery status, not its
  preserved failure record. No rewritten original, real configuration/App
  change, delivery, commit or push. Checks: 60 focused regressions, 2,344 Python tests
  passed with two opt-in skips, Ruff/privacy/diff passed. See
  [actual results and remaining quality boundary](
  chinese-publication.md#current-acceptance-and-request-boundaries).

- **Two-paper delivery attempt (2026-11-06, stopped; no new report):** an independent
  saved-material runner and frozen original-source quality checklists were prepared without
  importing old launchers or approvals. The isolated run used byte-estimate warnings only,
  not a runtime-capacity-observation gate; product defaults and real configs stayed unchanged.
  Full-source offline factual requests contained 84/76 targets and shared dynamic v5
  comparison schemas. The first actual Codex executable start exited at argument parsing:
  the runner incorrectly added optional `--json` before `exec`. This is an acceptance-runner
  bug, not a model, evidence or server-capacity result. One start, zero HTTP requests; no
  writer/final stage, retry, delivery or new report. The unnecessary flag was removed and
  command-construction regression added offline. The batch remains stopped and the fix has
  not been rerun within that batch; the separately authorized second pair above passed
  startup. Final checks at this earlier checkpoint: 23 isolated guards, 2,343 Python tests passed with two
  opt-in skips; Ruff/privacy/diff checks passed. No shared Python source fix was needed.
  Original reports/inputs and product state were preserved during the
  attempt; same-version two-paper quality acceptance remains pending. See
  [current acceptance](chinese-publication.md#current-acceptance-and-request-boundaries).

- **Research-layer closeout (2026-11-04, unreleased):** separate local finals are accepted
  for MemConflict (v4, 62 facts/25 paragraphs) and MemGuide (v5, 60/24). The later MemGuide
  final used one Codex start, about 414 seconds, and approved the edited c22 method paragraph
  and original c55 limitation. Keep both reports unchanged. Note the simplified AutoTOD
  baseline and unresolved A.I.C. formula description in any future revised candidate.
  English single-paper/daily indexed coverage and structured review-cache rejection now
  have offline production-path regressions. English retains one Verifier pass; structured
  Chinese uses facts plus final review. Same-version, normal-budget two-paper and packaged
  App acceptance remain pending. See [current acceptance and request boundaries](
  chinese-publication.md#current-acceptance-and-request-boundaries).

- **c22 paragraph coverage (2026-11-04, unreleased, offline):** the source supports the
  sequence and completed-session qualifier; the saved first method paragraph states only the
  broad order, and the next gives the construction details as c5. The later receipt confirmed
  c3 alone, so a model omission cannot be established. Structured targets now expose the
  existing per-paragraph coverage requirements. A positive decision without a required ID is
  rejected at that target, not diagnosed later as multiple missing facts. Saved-answer
  negative and synthetic positive controls preserve the strict gate and original artifacts.
  No new accepted report or real service call. See
  [scope and before/after](chinese-publication-history.md#c22-paragraph-coverage-offline).

- **Explicit c55 evidence recheck (2026-11-04, unreleased, real batch stopped):** the saved
  extraction and original 60 Chinese translations/24 paragraphs were reused unchanged.
  Only c55 received an explicitly selected original source block and a fresh fact decision;
  the other 59 English fact receipts were preserved. Current shared v4 fact/v5 final paths,
  exactly two Codex gpt-6-luna/xhigh starts, about 183 seconds. Eighteen offline guards and
  53 related regressions passed first. c55 and its original limitation paragraph both
  received supported decisions with their own evidence and explicit c55 coverage. The
  held-out-session evidence gap is resolved for these decisions, not by deleting the limit.
  Full report acceptance still failed: the raw answer supported 60 facts/24 paragraphs but
  omitted c22 from the first method paragraph's coverage list. Withholding that paragraph
  also lost c3 coverage; neither fact was rejected. Exact saved-answer replay confirms 60
  eligible facts/23 paragraphs and the same full-report error. No new report or draft was
  generated; the audit comparison must not be presented as an accepted replacement. Generic
  memory-construction wording and the more specific next paragraph need offline scope/
  coverage review; do not infer IDs from rationale or reuse old final approvals. All 149
  protected originals unchanged, real config/source/index unchanged during the batch,
  no matching batch/runtime process after exit. No Reader/writer/retry/repair/search,
  DeepSeek/NVIDIA access, delivery, App/package changes, staging, commit or push. Served model,
  internal requests, usage and cost unknown; existing manual App checks remain pending. See
  [actual recheck and remaining blocker](chinese-publication-history.md#explicit-c55-evidence-live-recheck).

- **Generalization evidence audit (2026-11-04, unreleased, offline):** c55's held-out-session
  qualifier existed in the saved English fact but is absent from its own selected quotations
  and matched contexts. The earlier fact review missed that gap; the final needs_review is
  grounded in its offered evidence, not proof the limitation is false. A separate confirmed
  code defect dropped existing matched text context from structured review while plain JSON
  review retained it. The structured fact/paragraph path now forwards only same-fact/anchor,
  same-source, uniquely source-validated literal context with hash and offsets. No new guessed
  citation, redundant evidence choice, altered anchor or automatic approval; comparison-unit
  caption behavior stays intact. c29's existing held-out context now reaches review; c55
  cannot borrow it. The missing original passage is retained only in an explicit editorial
  pending proposal, invalidating the old fact approval. Positive controls keep the full
  original limitation after fresh fact/final decisions; negatives remain blocked. No deletion
  of qualifiers or old-candidate rewrite. Sixteen new regressions; full Python 2,310 passed,
  two existing frozen-E2E opt-in skips; Ruff/privacy/diff pass. Full-source replay preserved
  46 protected original files. No real services, keys, Reader, App/config/package changes,
  delivery, staging, commit or push. At this offline checkpoint, real restoration of c55 was
  pending, not claimed solved by controls; the later real batch is recorded above. See
  [evidence and limits](chinese-publication-history.md#generalization-evidence-audit-offline).

- **Narrative-contract MemGuide report (2026-11-03, unreleased, real local gate passed):**
  reused saved extraction/fact review; one DeepSeek Flash thinking/high streaming JSON-mode
  writing request and one Codex gpt-6-luna/xhigh dynamic v5 final request, about 237 seconds.
  Current shared narrative scope and per-fact paragraph provenance were checked before the
  model boundaries. Twenty-four offline batch guards and 51 relevant regressions passed.
  Writer: 60 translations/24 paragraphs; all 27 approved result references in experiment prose.
  Final: 59 facts/23 paragraphs supported, one fact and its limitation paragraph needs_review.
  The latter's held-out-session qualifier lacks its own selected evidence; it existed in the
  saved English fact, not a new translation or adapter loss. It was excluded, not repaired or
  re-cited. Mandatory method/results remain covered, so the local report/draft rendered with
  no fallback sections. This is gate acceptance, not perfect accuracy or external publication.
  Source spot checks confirm scoped construction prose, independent generation inputs,
  mixed results, distinct correction stages and preserved source conflicts. Three captions
  needed no duplicate ordinary confirmation. Still not exhaustive method coverage; missing
  annotation extraction and table-heavy prose remain limitations. All 127 protected originals
  unchanged; no batch/runtime process match after exit. No Reader/fact-review/retry/repair/
  search/delivery, real config/App/package changes, staging, commit or push. Usage/cost and
  Codex served model unknown. Existing manual App checks remain pending. See
  [actual report scope and limits](chinese-publication-history.md#narrative-contract-live-acceptance).

- **Method narrative scope and paragraph provenance (2026-11-03, unreleased, offline):**
  writer and reviewer share an explicit indexed-facts-only scope; approved operations and
  an empty gap list do not prove an exhaustive workflow. Operation support retains only
  declared IDs; `precedes` is not proof of immediate adjacency. Paragraph-support records
  now keep each fact's exact quotes and positioned-source bindings, losslessly factored by
  the existing registry. No step/ID inference, quote reassignment, automatic paragraph
  repair or weaker gate. The preserved real fixture covers both failed paragraphs. The
  offline editorial comparison changes only those two texts, keeping all 16 other paragraphs,
  60 translations, support IDs and the original generation paragraph unchanged. It scopes
  the partial construction account and removes an already-explained, unbound consumer clause;
  it does not invent or approve the missing annotation operation. Original failures remain
  failed; old decisions cannot approve changed targets, and an explicit negative final
  decision still stops publication. Editorial positive controls reach the existing renderer,
  not real acceptance. All 107 protected replay files unchanged. Seven new regressions;
  full Python 2,294 passed/two existing opt-in skips; Ruff/privacy/diff pass. No live calls,
  secrets, Reader, App/config/package changes, delivery, staging, commit or push. Real model
  adherence and complete source-method coverage remain unverified; existing manual checks
  remain pending. See [scope and evidence boundaries](chinese-publication-history.md#method-scope-and-paragraph-support-offline).

- **Unified-contract MemGuide acceptance (2026-11-03, unreleased, real run stopped):**
  one DeepSeek Flash thinking/high streaming request regenerated 60 fact translations and
  18 paragraphs; all 27 approved experimental-result references reached prose before the
  one Codex gpt-6-luna/xhigh final request. Unified completeness preflight and v5 response
  validation passed; the three duplicate-caption cases used only complete-unit confirmation.
  Returned decisions: 60 facts/16 paragraphs supported, one method paragraph needs_review,
  one unsupported. The whole report remains unaccepted: post-review coverage stopped before
  rendering. One paragraph called a partial construction sequence the whole workflow while
  omitting source-listed confirmation annotation; the current operation index does not
  separately represent that stage. Relative order was not shown false. Another paragraph
  mentions generation input without binding the c16 fact/evidence available elsewhere; the
  statement is source-supported but not supported within that paragraph's selected choices.
  No reply, paragraph or ID was repaired. About 206 seconds; no Reader/fact-review/retry/
  repair/search/delivery operations. All 109 protected originals preserved, no remaining
  batch process observed. Nineteen offline batch guards and 54 related regressions passed;
  a pytest old-temp cleanup warning remains recorded, with no manual cleanup. No App/config/
  package changes, staging, commit or push. Candidate and comparison are retained, not an
  accepted final report. Next offline work concerns method completeness and support binding;
  existing manual App checks remain pending. See [latest actual outcome](chinese-publication.md).

- **Unified publication obligations and bundled context (2026-11-03, unreleased, offline):**
  writing, final-review preflight and post-review coverage now share one function over
  reviewed method/setup and the existing experimental-result fact index. No paper IDs or
  metric keyword selection. MemGuide's 27 approved result references are covered by the
  manifest; the saved real candidate's 22 omitted result references now block writing and
  cached-candidate final review before another provider call. Related facts can form normal
  prose; no appended fact ledger satisfies coverage. Comparison units keep their literal
  source context and explicit confirmation, without re-offering the same-source/same-location
  caption as another choice. The three actual duplicate cases retain complete units; extra
  or changed text and incomplete units remain independently checked or blocked. Changed
  target identities prevent transplantation of old replies; the original failure remains
  failed. Offline source reuse yields a 24-paragraph editorial control, with unchanged 60
  fact translations and explicit synthetic final decisions, not real acceptance. Eighteen
  new regressions; full Python 2,287 passed/two original opt-in skips; Ruff/privacy/diff passed.
  Eighty-three replay originals preserved; historical MemConflict receipt remains readable.
  No services, keys, Reader, App/config/package changes, delivery, staging, commit or push.
  Real model adherence and final-report acceptance remain pending; existing manual checks
  remain pending. See [unified contract and limits](chinese-publication-history.md#unified-publication-contract-offline).

- **Scoped MemGuide writing and v5 final review (2026-11-03, unreleased, real run stopped):**
  reused the saved extraction and 60 reviewed facts/9 operations/7 links. One DeepSeek Flash
  thinking/high streaming request generated 60 translations and 14 paragraphs; one Codex
  gpt-6-luna/xhigh start reviewed the resulting dynamic v5 targets. About 215 seconds total.
  Local source audit supports the corrected response-generator inputs and independently
  described evaluator inputs. Raw final labels were 60 fact/14 paragraph supported with
  21 true comparison checks, but none are effective final approvals: strict validation
  rejected c47's absent ordinary citation; c46/c52 have the same defect. Their caption text
  is also present literally in the confirmed comparison units; this is not evidence of a
  numerical misreading. No reply was repaired or published. Independently, c33/c48 JGA/Slot
  Accuracy comparisons are translated but absent from body prose. They were not writer
  coverage obligations despite being final acceptance requirements, and the launcher lacked
  the matching pre-review guard. Those gaps were unresolved at that checkpoint; the later
  offline repair above does not turn this failed real run into acceptance. No new
  accepted Chinese report. Nineteen offline batch guards and 73 shared regressions passed
  before execution. All 86 protected originals preserved, no remaining process observed.
  Zero Reader/fact-review/retry/repair/search/delivery operations; no App/config changes,
  staging, commit or push. No cancellation signal or additional call after failure. The
  candidate is retained for comparison, not substituted for an approved report. See
  [actual latest outcome and unresolved boundaries](chinese-publication.md).

- **Writing scope and condition retention (2026-11-03, unreleased, offline):** the shared
  writer now uses each reviewed operation's own inputs/outputs rather than a system-wide
  input list. Detailed prose separates method-only support from independent measurement
  support; explicitly shared method/evaluation facts retain their role. No keyword classifier,
  new Reader pass, stored field, App change or second pipeline. This checks paragraph
  organization, not semantic correctness; exact final review and coverage remain mandatory.
  No automatic paragraph salvage or appended-ledger coverage is introduced; the existing
  final completeness gate and renderer fallbacks are unchanged.
  The saved MemGuide control changes only experiment paragraph 4, retaining the evaluator's
  original sentence; the correct method prose, other 30 paragraphs and all 60 translations
  are unchanged. Original v5 replay still fails on missing c30 coverage. Revised prose reaches
  the public body under explicitly artificial test decisions, not new real approvals.
  MemConflict's 62-fact/25-paragraph original v4 receipt stays readable. Twelve new regressions;
  full Python 2,269 passed/two original opt-in skips. No services, keys, new extraction,
  App/config/package changes, delivery, staging, commit or push. Real writer adherence and
  revised-candidate final acceptance remain unverified; existing manual checks remain pending.
  See [scope repair and offline evidence](chinese-publication-history.md#independent-method-and-measurement-paragraphs-offline).

- **MemGuide v5 final-only acceptance (2026-11-03, unreleased, real run stopped):** the
  unchanged Chinese candidate reached one Codex gpt-6-luna/xhigh start through the new shared
  v5 schema path. Structured validation passed: 60 facts and 30 paragraphs supported, one
  paragraph unsupported; all 33 comparison checks true. Both old wrong-column cases used
  complete original JGA/Slot Accuracy units. These are model decisions for this case, not
  accuracy or replication scores. The rejected experiment paragraph mixes retrieval inputs
  with response-generation inputs, inconsistent with source equation 4 and the candidate's
  own method section. Its valid evaluator-input clause c30 was supported separately but lost
  its only reviewed prose coverage when that mixed paragraph was rejected. The shared
  completeness gate stopped before final rendering; no accepted new Chinese report exists.
  A local unchanged-candidate/decision preview is explicitly not a publication artifact.
  Sixteen offline launcher/guard cases and 66 shared regressions passed before execution.
  Actual batch: one Codex start, about 202 seconds, zero separate HTTP/API-key/Reader/writer/
  retry/repair/search/delivery calls; all 88 protected originals unchanged. App/configuration
  and old results preserved; no staging/commit/push. Candidate prose was not repaired or
  promoted. Remaining work is a coherent stage-specific correction preserving valid context,
  not another extraction or automatic rerun. Manual App and other pending checks remain
  pending. See [current source-grounded outcome](chinese-publication.md).

- **Closed comparison evidence (2026-11-03, unreleased, offline repair):** the structured
  shared review channel now uses v5 fixed comparison-unit confirmations for unresolved table
  assertions with their own positioned evidence. Literal JGA/Slot Accuracy cases carry all
  eight original cells; no pair/direction/metric alias is guessed or numeric string split.
  Unknown aliases retain original columns for explicit semantic review. Missing/conflicting
  source cells, foreign sources, wrong pages and absent/false/duplicate-key confirmations
  cannot support a comparison. Paragraphs inherit the same source units; ordinary citations,
  source conflicts, atomic bindings and evidence gates remain intact. Prose-only definitions
  are not misclassified as numerical comparisons. The real old wrong-column/duplicate replies
  remain unchanged and cannot be promoted as v5 decisions. V4 receipts stay independently
  readable; changed target/schema/cache identities isolate v5 and invalid replies are not
  cached. This is model-review schema only, not an App wire/UI or Reader change; non-schema
  legacy review does not acquire these guarantees. Twenty-four new regressions; full Python
  2,257 passed/two original opt-in skips; Ruff/privacy/diff passed. Complete saved-source
  replay reaches Chinese rendering with 60 facts/31 paragraphs and 17 comparison-aware
  targets under explicitly artificial editorial controls, not real approvals. MemConflict's
  original 62-fact/25-paragraph v4 receipt and report bytes remain valid/unchanged; 56 prior
  replay files are preserved. No new services/keys/Reader/writer/App/config/delivery/staging/
  commit/push. At that offline checkpoint, real v5 behavior remained unverified; the later
  real outcome above is stopped, not final-report acceptance. See
  [contract changes and offline limits](chinese-publication-history.md#closed-table-comparison-units-offline).

- **MemGuide final-only acceptance (2026-11-03, unreleased, real run stopped):** unchanged
  saved Chinese input and prepared full-source v4 schema reached one authorized Codex
  gpt-6-luna/xhigh invocation. All 91 targets returned, but c48 repeated eight references
  twice; strict validation stopped before applying decisions or rendering a final report.
  Raw 60 fact/31 paragraph `supported` labels are not effective approvals. Read-only source
  spot checks also find c33 selecting coherence 2.08 instead of JGA 0.80, and c48 selecting
  ROUGE 43.49 while omitting a slot-accuracy comparison cell. Request maps resolve exactly
  to those cells, not through a changed adapter. Source comparisons are supported, but
  deduplication alone cannot make the selected evidence complete. No repair/promotion was
  applied. One Codex start, zero separate HTTP/key/Reader/writer/retry/search/delivery calls,
  about 138 seconds. Fifteen isolated guards and 71 focused shared regressions passed;
  Ruff/privacy/diff passed. Originals, App, real configuration and packages remain unchanged;
  no staging/commit/push. Next work should address target/evidence-selection consistency,
  not another Reader or writer run. See
  [actual final-only outcome](chinese-publication-history.md#single-final-review-stopped-on-invalid-evidence-selection).

- **Mixed-script reference boundary (2026-11-03, unreleased, offline repair):** the shared
  English-reference matcher now accepts Chinese-adjacent `在Table 6的` without matching inside
  ASCII words/identifiers or treating the table number as a new measurement. Reference kind,
  number, measured-value order and units remain checked. Fifteen new positive/negative cases
  include literal real-output excerpts and the verified composition entry. Exact full-source
  replay of the saved fact receipts and writer answer now retains all 60 translated facts and
  31 paragraphs unchanged; no prose, support IDs or decisions were repaired. The prepared v4
  final contract contained 60 facts/31 paragraphs awaiting real final-language review.
  All 22 saved batch files remain byte-identical. Focused 71 tests and full Python 2,233
  passed/two original skips; Ruff/privacy/diff passed. The subsequently approved budget was
  final review only,
  Codex gpt-6-luna/xhigh, one start/no separate HTTP, 20-minute request/30-minute batch;
  the actual stopped result is recorded above. This offline repair had no Reader/writer/
  service/credential access, App/config/package
  changes, delivery, staging, commit or push. See
  [fix, replay and pending final review](chinese-publication-history.md#mixed-script-reference-boundary-offline).

- **Exact review reuse and Chinese continuation (2026-11-03, unreleased):** the shared fact
  entry now validates original v4 receipts and reuses only unchanged supported targets, with
  caller-pinned source bytes and separate original provenance. No positional mapping, guessed
  IDs, synthesized model reply or final-language reuse is allowed; normal App/CLI runs do not
  automatically import old decisions. In the unique real continuation, 58 facts, nine
  operations and seven links were reused; only c46/c47 were requested and both passed.
  DeepSeek then returned 60 Chinese fact translations and 31 explanation paragraphs, but a
  local Unicode word-boundary error misclassified the table number in `在Table 6的` as a new
  measurement. c42's four real scores and their order were unchanged; this is a confirmed
  local false rejection, not a changed-number model result. The batch stopped after one
  Codex start/one HTTP, about 93 seconds; final review did not run and no final Chinese report
  passed. The candidate remains unverified and original files are preserved. Sixteen new
  shared regressions (one post-run default-call compatibility check), 30 offline guards and
  final full Python 2,218 passed/two original opt-in skips;
  Ruff/privacy/diff passed. No Reader rerun, retry, source search, App/config/package change,
  delivery, staging, commit or push. Next repair is the confirmed reference-boundary defect,
  not another Reader pass or a new probe. See
  [actual results and acceptance limits](chinese-publication-history.md#exact-receipt-reuse-and-bounded-chinese-continuation).

- **Whole-page PDF caption ownership (2026-11-03, unreleased, offline repair):** column
  captions are now checked against their original-page ownership before assigning numeric
  grids. A full 555-word original page reproduces the former clipped-caption collision;
  eight literal cells are now correctly bound. Renumbered captions work without special
  cases. Missing cells/headers, glued values and text disagreement stay unresolved; malformed
  first numeric rows cannot silently become headers. Layout identity v3 invalidates old
  derived metadata without rewriting original files. The latest real batch had stopped
  before writing (one Codex start, zero HTTP, about 129 seconds); it is not a new Chinese
  report pass. An offline audit validates its original schema and compares current target,
  selected-proof and fact-binding identities: 58 supported facts, nine operations and seven
  links remain eligible for exact reuse. c46/c47 have changed evidence and still require new
  explicit review; c4 remains withheld. Whole-response replay correctly fails against the
  changed full contract. Seven new regression cases; focused table tests 91 passed, full
  Python 2,202 passed with the same two opt-in skips; Ruff/privacy/diff passed. No automatic
  decision-import feature was added. Existing manual
  App/readability acceptance remains pending; no new service/key access, Reader run, App or
  package update, sending, staging, commit or push. See
  [scope and reuse limits](chinese-publication-history.md#whole-page-caption-ownership-and-review-reuse-offline).

- **Evidence through Chinese publication (2026-11-03, unreleased, offline):** shared source
  context now distinguishes quoted text, literal table measurements and Reader comparisons.
  Original paired strings, metric labels and conflicts remain intact; no number/ID pairing is
  guessed. Text-source observations do not require cells, and table measurements reference
  existing anchors without repeating whole quotes for every cell. Fresh local table ambiguity
  and anchor-valid Reader proposals can enter structured factual review, not directly become
  public. Content/source changes, previous decisions and invalid/incomplete replies cannot
  promote them; final review cannot use this exception. Evaluation indexes remain original
  proposals, with locally unresolved conditions visible to writing/review/diagnostics. Verified
  coverage, whole-role preservation and stopping on actual rejected conditions remain active.
  Full-source replay also fixes model-name/dataset-version quantity false positives while
  retaining ordered values, units, names and parameters. The same human-authored offline
  Chinese control now reaches method flow, mixed JGA results, task success, the single-session
  variant and source discrepancies. This is not a new real model report: the baseline is an
  old-eligibility projection; five withheld assertions reach prose only under explicit offline
  decisions, while c4 remains nonpublic with its scope gap retained. MemConflict's original
  receipt validates under its own schema and its accepted report bytes are unchanged; old
  answers are not mapped to changed targets. Thirty-six new regressions; full Python 2,195
  passed, two opt-in tests skipped; Ruff/privacy/diff passed. No services/keys/Reader rerun,
  App/config/package changes, searches, deliveries, staging, commit or push. Real acceptance
  needs a separately approved budget. See
  [full scope and comparison limits](chinese-publication-history.md#evidence-admission-through-chinese-publication-offline).

- **Experiment cells and pending assertions (2026-11-03, unreleased, offline replay):** existing
  experiment proposals now retain explicit source/table/cell identities and exact assertion
  associations in the shared review context. Literal row/metric identity is resolved before
  checking values; no pair splitting, numeric ordering, metric aliases or ID guesses. MemGuide's
  25 saved proposals and 81 observations are preserved. Two r22 observations bind Table 5 JGA:
  MemGuide* on SGD 0.846 and MultiWOZ 2.2 0.879, linked to unchanged c51. The other 79 remain
  unbound by this resolver, not newly judged false. Table 12's 10.09 / prose 10.90 conflict and
  original uncertainty are retained. Eligible v4 fact targets receive only their own cell
  references; excluded assertions remain nonpublic proposal context, not automatically admitted
  or approved. All six withheld assertions still need appropriate whole-assertion review;
  there is no new Chinese report or real-model acceptance. Twenty-six added regressions;
  full Python 2,159 passed, two opt-in tests skipped; Ruff/privacy/diff passed. Saved-source
  replay retains 66 fact/method targets and the complete pending experiment catalog. No Reader
  rerun, live requests, key reads, App/config changes, sending, staging, commit or push. See
  [bindings and remaining boundaries](chinese-publication-history.md#experimental-cell-and-assertion-bindings-offline-replay).

- **Six saved evidence rejections (2026-11-03, unreleased, offline audit):** original PDF/text
  checks did not find wrong main numbers in these six Reader assertions. Confirmed PDF-input
  defects are fixed: column regions, single-value tables, detached variant markers and literal
  missing-value dashes. Exact quoted source rows now select the table even when a neighbouring
  caption is present; multi-table quotes remain ambiguous. Parser-versioned layout metadata
  refreshes without rewriting old records. Table 2/5/12 cells are recovered, not approved.
  All six original assertions remain nonpublic: compound result/metric bindings, MS-TOD scope
  and source contradictions still need explicit review. No keyword/metric aliases, number or
  ID inference, prompt changes, automatic evidence repair or publication bypass. Twenty-eight
  added regressions; full Python 2,133 passed, two opt-in tests skipped; Ruff/privacy/diff passed.
  Saved assertions/evidence and prior results are unchanged. No Reader rerun, live service,
  secret access, App/config/package change, sending, staging, commit or push. See
  [case-by-case findings and limits](chinese-publication-history.md#six-saved-evidence-rejections-offline-audit).

- **Method scoring and review catalog (2026-11-03, unreleased, offline repair):** the latest
  authorized real batch passed MemConflict's v4 final review, retaining all 25 saved Chinese
  paragraphs and 62 facts; MemGuide completed extraction but stopped before fact review.
  Actual usage: two Codex starts, zero HTTP requests, about 391 seconds; no retries or DeepSeek
  credential read. Its `score` method step was filtered by a lexical method/result heuristic,
  then still referenced by the method-review builder. The shared repair removes that heuristic
  and distinguishes the review subset from the full, status-bearing source fact catalog.
  Filtered support is context only: dependent method targets cannot be approved, and ordinary
  fact/paragraph eligibility is not expanded. The saved full MemGuide answer now constructs
  66 targets offline; explicit test decisions bind nine operations/seven links, while negative
  controls keep blocked methods nonpublic. Six other evidence-anchor rejections remain open.
  Twenty new regressions; full Python 2,105 passed, two opt-in tests skipped;
  Ruff/privacy/diff passed. This repair has no new real-model or final Chinese acceptance.
  Old results, unrelated work, App and real configuration remain unchanged; no service/key
  access, sending, staging, commit or push. See
  [scope and remaining limits](chinese-publication-history.md#method-scoring-and-review-catalog-offline-repair).

- **Final review citations (2026-11-03, unreleased, offline implementation):** schema-capable
  shared review now uses v4: each target retains an explicit judgment, reason and paragraph
  coverage, but cites only its selected short evidence references instead of filling every
  offered boolean. Target IDs, full sources, per-cell evidence scope, method/experimental
  coverage and positive-evidence requirements are unchanged. Duplicate/foreign/missing/malformed
  citations fail without deduplication, inferred IDs, completed decisions or extra calls.
  V3 boolean responses remain independently validated and cannot approve new v4 requests;
  old-cache validation remains active, new schema/prompt identities isolate requests, and no
  old result/cache is rewritten. New audits record the schema ID and exact raw answer.
  The actual saved 87-target checklist reconstructs identically. Schema size decreases from
  71,577 to 50,982 characters; its historical 664 booleans have an equivalent 219 selected
  references. Size-only re-encoding retains the original defects and still fails, not a new
  approval. Both complete sources/PDFs reach Chinese reports with explicit offline editorial
  controls and unchanged public prose. Bad final citations preserve candidates but publish no
  report or retry. Thirty-four added regressions; full Python 2,085 passed, two opt-in tests
  skipped; Ruff/privacy/diff passed. Local review found no further blocker; all 237 protected
  files and unrelated work remain unchanged. At that offline checkpoint the stopped real batch was
  still unaccepted;
  v4 model adherence, semantic
  judgment and reading quality need separately budgeted real acceptance. No service/key access,
  App/config/package changes, sending, staging, commit or push. See
  [complete implementation and acceptance limits](chinese-publication-history.md#final-review-citations-offline-implementation).

- **Shared evidence presentation (2026-11-03, unreleased, offline implementation):** latest
  real MemConflict extraction/factual review/Chinese writing/final review used three Codex
  starts and one HTTP request, about 661 seconds, then stopped. The final reply contained a
  positive ranking decision with no evidence and an unrelated reason, plus a false claim
  that another offered assertion was absent. No new final report passed; MemGuide did not run.
  These defects are in the original model answer, not a Python reason/target reassignment.
  Schema-capable shared review now sends repeated exact evidence once and uses a consistent
  `assertion.text` position; source scope, canonical IDs, output v3 and strict publication
  gates are unchanged. The actual shared request builder reduces the saved input from
  801,087 to 425,371 characters (46.90%) with lossless source/context/target reconstruction.
  All 87 decisions and 664 booleans remain: output burden and real model consistency are not
  solved by this offline measurement. The reduced conservative estimate still exceeds the
  declared soft plan; character/byte counts do not establish actual token use or capacity.
  Existing caches remain, but the new prompt has a different cache identity. Two complete
  source/PDF controls reach Chinese reports using explicit offline editorial decisions,
  not new model approvals. The old bad reply still fails. Eighteen added regressions;
  full Python 2,051 passed, two opt-in tests skipped; Ruff/privacy/diff passed. Local review
  found no further blocker; 179 protected files and unrelated work remain unchanged.
  No live services, credentials,
  App/config/package changes, sending, staging, commit or push. See
  [implementation and acceptance boundary](chinese-publication-history.md#shared-evidence-presentation-offline-implementation).

- **One evaluation fact ledger (2026-11-02, unreleased, offline):** new Reader output extracts
  evaluation facts once in `claim_units`; data-construction, available-input and measurement
  roles reference those exact IDs instead of creating separately reviewed summary assertions.
  Chinese composition and final coverage use the same ledger. Unknown/mixed references and
  unavailable required facts stop; references do not manufacture approval or prose coverage.
  Historical context/IDs and real responses stay separate, without semantic ID remapping.
  Full saved MemConflict/MemGuide texts and original PDFs reach Chinese reports using explicit
  offline editorial controls: 15/nine factual targets, no extra evaluation-summary targets.
  This is an engineering check, not a live-model improvement or final quality pass. Twenty-four
  added regressions cover positive and rejected factual/final paths; full Python 2,033 passed,
  two existing opt-in tests skipped; Ruff/privacy/diff passed. Local read-only review found no
  further blocker in this slice. Original inputs and prior results remain unchanged.
  No service/key access, App/config/package changes, sending, staging,
  commit or push. Reader prompt/schema and changed review inputs use existing cache isolation;
  future requests may miss old entries. Actual new-contract extraction/role correctness and
  final Chinese quality still need separately authorized acceptance. See
  [contract and evidence limits](chinese-publication-history.md#one-evaluation-fact-ledger-offline).

- **Abstention and paragraph consistency (2026-11-02, unreleased, offline repair):**
  the latest real final-only check reused saved MemConflict analysis and Chinese writing:
  one Codex start, zero HTTP, about 224 seconds, no retry. It returned all 81 decisions but
  stopped because one uncertain fact selected no evidence; its dependent paragraph was
  nevertheless marked supported by the model. No final report passed or MemGuide run occurred.
  Well-formed v3 nonpublic decisions can now abstain without a format failure; positive
  approvals still require evidence. Malformed/missing/foreign choices remain invalid and
  legacy validation is unchanged. A paragraph with unapproved support now has an explicit
  effective `needs_review` status, while original text, IDs and raw model decisions remain.
  Unrelated valid paragraphs are retained; required method/evaluation coverage still blocks
  complete publication. The exact saved response replays without target/schema changes:
  26 paragraphs remain approved, one is held, and the report stops at the coverage boundary.
  This is not a corrected model judgment or final-report pass. Sixteen new regressions;
  full Python 2,009 passed, two existing opt-in tests skipped. No new model/service/key access,
  research, App/package changes, sending, staging, commit or push. Final Chinese quality
  remains unaccepted. See [abstention and consistency boundaries](chinese-publication-history.md#abstention-and-paragraph-consistency-offline-repair).

- **Mixed evidence and fixed evidence choices (2026-11-02, unreleased, offline repair):**
  historical checkpoint; the newer real final-only result and abstention semantics are above.
  the latest authorized batch reused MemConflict's real Reader and ran factual/method review,
  Chinese writing and final review: two Codex starts, one HTTP, about 598 seconds, no retry.
  Final review repeated evidence IDs in three targets and stopped; the Chinese text is only
  a candidate, no final report passed, and MemGuide was not started.
  A deterministic registry defect also hid selectable ordinary-text evidence when the same
  claim had positioned table cells, causing the source's explicit 12-instance count to be
  marked unresolved. Text and cell evidence now coexist; missing positioned cells still fail.
  New v3 requests use required boolean choices under short source-bound references rather
  than model-copied hash arrays. Raw replies and canonical bindings are preserved; statuses
  and reasons are not inferred or upgraded, and old failed replies are not deduplicated or
  migrated into approvals. Existing review-cache identities isolate the new schema.
  Offline replay retains 81 final targets, restores two text references for the mixed claim,
  keeps its 84 table cells, and creates zero new approvals/reports. Nineteen added regressions;
  full Python 1,993 passed, two existing opt-in tests skipped. Two-paper pipeline controls
  pass using declared offline judgments, not evidence of live-model quality. App, real
  configuration and original results remain unchanged. No new service/key access, sending,
  staging, commit or push. Remote v3 adherence and final Chinese quality still need separate
  authorization. See [contract and acceptance limits](chinese-publication-history.md#mixed-evidence-and-fixed-evidence-choices-offline-repair).

- **Positioned table evidence and target-level review (2026-11-02, unreleased, offline):**
  historical checkpoint, superseded by the latest real-batch status and v3 repair above.
  shared PDF input now supplements unchanged text with document-bound rows, model groups,
  column paths and literal cells. Entire raw row spans must agree with positioned data;
  unrecognized or missing rows cannot be dropped. Schema-capable review uses v2 per-target
  assertions and source citations, with no guessed IDs or English-reason remapping.
  Table-content changes invalidate approvals; old v1 replies cannot approve a new request.
  Ordinary JSON-provider review remains on its previous contract, not a claimed schema upgrade.
  Two complete saved papers/PDFs reach Chinese reports using declared offline editorial
  controls, with a table-source on/off comparison. These are not new real-model reports.
  A separate unchanged real-return replay recovers five additional candidates for factual
  review, with zero new model approvals. The original model's reason/status inconsistencies,
  source conflicts and figure interpretation remain unresolved rather than auto-approved.
  Forty-eight added regressions; full Python 1,974 passed, two existing opt-in tests skipped;
  independent review's five reproduced layout issues fixed; Ruff/privacy/diff passed.
  App sources/packages, original results and real configuration preserved. No service/key
  access, sending, staging, commit or push. Final-model quality and frozen-App extraction are
  still unaccepted; next real acceptance requires a single separately confirmed batch.
  See [input, contract and acceptance limits](chinese-publication-history.md#positioned-table-sources-and-target-level-review-offline).

- **Retrieval-set and table-header repair (2026-11-02, unreleased, offline):** the latest
  real batch requested Codex `gpt-6-luna/xhigh` for Reader and factual/method review: two
  Codex starts, zero HTTP, about 229.5 seconds, then a stop before writing/final review or
  MemGuide. All 57 review targets were returned; this is not a semantic-quality pass.
  The local gate missed `K∈{2,5}` and the Table 4 caption beyond a four-line header scan.
  Explicit finite retrieval sets and bounded structural header scanning now recover three
  candidates for review, without creating model approvals or reconstructing table cells.
  Offline original-PDF inspection confirms several rejected values; glued extraction and
  the source's EUG-definition conflict still block some assertions. The raw Verifier contains
  a wrong-scope operation reason and an affirmative reason paired with `needs_review`;
  exact normalization proves no program-side reason/ID swap. Keep these model inconsistencies
  unresolved, and do not reuse the old checklist to approve newly eligible facts.
  Thirty-nine new regressions; full Python 1,926 passed, two existing opt-in tests skipped;
  independent review's three boundary cases fixed and rechecked; Ruff/privacy/diff passed.
  App, original reports/results and real configuration preserved.
  No live calls, credentials, packaging or Git publication. Final Chinese output remains
  unaccepted for this batch. See [repair and remaining boundaries](chinese-publication-history.md#retrieval-sets-and-multi-line-table-headers-offline-repair).

- **Finite review checklist and typed method facts (2026-11-02, unreleased, offline):**
  the preceding real MemConflict acceptance reused its saved Reader and stopped after one
  DeepSeek request (about 101 seconds). Ten operation and seven link decisions carried
  explicit identities, but fact decisions covered 47/48 targets; four links cited a fact
  about a different order. No Chinese writing/final review or new report occurred.

  Schema-capable Verifiers now fill a required, content-bound target object through the
  existing schema channel. Invalid replies do not authorize publication or enter the
  constrained review cache. Reader operations, conditions and endpoint-specific relations
  share `claim_units`; new links cite their own relation fact. No reason parsing, guessed
  identifiers, completed decisions or silent provider fallback is used. Ordinary JSON
  providers do not gain an unverified schema guarantee; model routes remain unchanged.

  Both complete saved sources reach Chinese method/experiment/limitation prose and exact
  final review in isolated offline controls. Human-authored controls are not new model
  results or a live quality pass. Full-source replay additionally fixed a reproduced
  numeric-narrative/table-row misclassification, reusing the existing structural row
  parser while retaining wrong-method/value rejection. Original results, App and real
  configuration remain intact. Real new-schema extraction/review quality is still pending;
  no service, credential, packaging or Git publication action is part of this slice.
  Verification: 44 added regressions; 1,887 Python tests passed, two existing opt-in frozen
  tests skipped; Ruff, privacy and diff checks passed.
  See [contracts and acceptance limits](chinese-publication-history.md#finite-review-targets-and-typed-method-facts-offline).

- **Identified method-operation review (2026-11-01, unreleased, offline repair):** that earlier
  real batch stopped after one Codex start and one DeepSeek HTTP request, about 273 seconds.
  SRS/top-K obtained real factual approval; EUG's source conflict remained unresolved.
  Ten unlabelled per-operation decisions collided with the per-paper aggregate contract;
  no Chinese writer/final reviewer request or MemGuide run occurred. No final report passed.

  The canonical operation review now returns exactly one explicit source URL + operation
  claim ID per decision. Relationships retain exact source URL + endpoint identities. Each
  operation saves its own source-bound review; missing, duplicate, foreign, unknown, rejected
  or malformed records cannot authorize writing. No IDs are guessed from reason text and
  the original ten records are not merged, relabeled or promoted. Historical flat indexes
  retain their separate existing handling, which cannot approve operation records.

  Twenty-five new regressions and existing two-paper daily/single-paper controls cover the
  shared path. Full Python: 1,843 passed, two existing opt-in frozen tests skipped. No added
  model stage, App change, real service/credential call, package or Git publication occurred
  during this repair. Actual Verifier adherence to the new format and final Chinese quality
  remain pending separate real acceptance; original results and real configuration are preserved.
  See the [contract and evidence boundary](chinese-publication-history.md#identified-method-operation-decisions-offline-repair).

- **Evidence and method responsibility boundaries (2026-11-01, unreleased, offline repair):**
  an earlier real source-block batch stopped after one Codex start (about 200 seconds), zero
  HTTP requests and no DeepSeek credential read or MemGuide run. Its 54 claims/nine operations
  and 345 exact source selections parsed, but local entity checking rejected method support
  `c14`. There is no new final Chinese report or two-paper quality pass.

  Fixed the generic-phrase entity error without term exceptions, while preserving explicit
  identities/versions and numeric/depth checks. Method proposals now expose exact support
  assertions to the existing Verifier; a true condition does not automatically establish an
  action. Self-dependencies fail parsing and writing-time validation, without deleting edges
  or inferring alternative steps. No new stage, App behavior or model route is added.

  Twenty regressions plus full Python pass: 1,818 passed, two existing opt-in frozen tests
  skipped. Unchanged-source replay clears `c14`/`c29` locally without adding semantic approvals;
  the original complete answer still fails on its self-link. Original files, real configuration,
  App and index are preserved. No service/credential call occurred in this repair. Wrong role
  judgments remain a model risk, not solved by structural tests; actual extraction and final
  Chinese quality remain pending separately authorized real acceptance. See the
  [scope, root causes and verification boundary](chinese-publication-history.md#local-evidence-and-method-role-boundaries-offline-repair).

- **Earlier bounded evidence and named materials (2026-11-01, offline checkpoint):**
  the latest real batch stopped after one Codex Reader start (about 186 seconds), zero HTTP
  requests and no MemGuide run. The original 45-claim/nine-operation answer remains unchanged
  and rejected: its bracketed ranges also include overlong/cross-page selections, while its
  method records conflate action assertions and named products. It is not a final report.

  Shared Reader input now offers same-page, bounded original blocks via exact `source_id`
  selections and a concrete schema enum. Methods name their inputs, outputs and conditions,
  each supported by existing facts; an action and its named product may share support but
  cannot inherit approval. Existing semantic/connection review and exact Chinese coverage
  remain mandatory. No App, stage, registry, automatic repair or lowered gate is added.

  Fifteen additional regressions and the full Python suite pass: 1,798 passed, two existing
  opt-in frozen tests skipped. Both full saved sources reach Chinese reports through the
  production daily path with explicitly editorial controls and blocked external IO. The
  stopped live answer is not repaired. Preservation checks cover 453 original/live/App files;
  real configuration and the Git index are unchanged. No service or credential calls occurred.
  Remote schema acceptance, actual extraction/role quality and readable final output remain
  pending separately authorized real acceptance, not established by offline controls. See the
  [current contract and limits](chinese-publication-history.md#bounded-source-selections-and-named-method-materials-offline).

- **Earlier source selections and scoped method operations (2026-11-01, superseded contract):**
  fresh Reader evidence selects URL/text-bound source-line IDs; shared code materializes
  ordinary anchors without asking a model to copy text or formulas. Complete input remains
  lossless; one evidence range is bounded and same-page. Invalid references stop without a
  repair call. The canonical method schema now associates each operation's scope, inputs,
  outputs and conditions with the existing factual ledger; legacy records are not rewritten.

  Existing factual and connection review, source-bound approvals, Chinese composition and
  final-language coverage remain in one shared pipeline. Correct controls reach Chinese prose;
  wrong roles or edges stop before writing without promoting or discarding independently true
  facts. No App, route, configuration field, model stage or publisher behavior was added.

  Thirty-five new tests include both papers and twelve actual daily/single-paper paths;
  full Python: 1,783 passed, two existing opt-in frozen tests skipped. The private comparison
  uses complete saved sources and explicitly editorial Reader/writer/reviewer controls,
  not fresh model output or a live quality pass. Original reports, PDFs, App and real
  configuration are unchanged. Real model selection, role extraction and readable final
  reports remain pending separate end-to-end authorization. See the
  [contract, tests and limits](chinese-publication-history.md#source-selections-and-scoped-method-operations-offline).

- **Method acceptance and quote audit (2026-11-01, unreleased, offline repair):** the latest
  authorized shared-schema Reader batch stopped after one Codex start (about 213 seconds),
  zero HTTP requests, no DeepSeek credential access and no MemGuide run. The acceptance runner
  mistakenly treated nonempty free-text gap notes as missing core method structure. It now
  retains the notes for review and separates structural and literal-anchor checks; no semantic
  approval or method completeness is inferred from an empty notes list.

  Fixed a shared entity false rejection for generic `LLM-generated` / `AI-generated`
  descriptions, preserving real names, versions and numeric checks. The saved Reader still
  has invalid original quotations: `c9` joins nonadjacent sentences; `c13`/`c14` rewrite
  formulas; an additional `c3` anchor changes the original wording. They are not repaired or
  approved by replay. Method roles also mix timeline settings, statistics and metrics with
  operations/outputs; existing factual review must check roles and links, not infer them from
  true endpoints. No prompt, App, real configuration, original result or package was changed.

  Full Python: 1,748 passed, two existing opt-in frozen tests skipped; 15 private runner tests
  passed offline. The comparison preserves original excerpts and makes editorial controls
  explicit. It is not a final Chinese report or a live quality pass. Correct extraction and
  real factual/writing/final review remain pending separate authorization, not an automatic
  continuation. See the [diagnosis and scope](chinese-publication-history.md#acceptance-notes-literal-quotes-and-method-roles-offline-repair).

- **Method extraction to Chinese explanation (2026-10-31, unreleased, offline verified):**
  the Reader's method index references existing atomic input/operation/output facts and explicit
  relationship claims, each with its own anchors. List position does not imply order. Roles and
  connections are checked in the existing factual review; source-bound approvals cannot survive
  changed claims, evidence or flow. Reviewed readings now reach the writer through both actual
  daily and single-paper entries. Final Chinese coverage applies to method facts and connections,
  not only to standalone claims. No extra Chinese stage or English review round was added.

  Twenty-nine new regressions include eight production-entry cases, partial evidence, unknown
  order, role errors, rejected/foreign/duplicate connections and stale approvals. Full Python:
  1,734 passed, two existing opt-in frozen tests skipped. Original method summaries are not
  guessed or automatically repaired; old readings without an index remain readable.

  The ignored two-paper comparison uses saved full text and explicitly editorial Reader/writer
  controls with synthetic review responses. It demonstrates connected methods with step/source/
  paragraph traceability, not new live extraction or measured model quality. No App, real
  configuration, original report or package was changed. Real acceptance of the new method
  contract remains pending explicit models and budget. See the
  [method-flow contract and offline evidence](chinese-publication-history.md#method-facts-connections-and-chinese-explanation-offline).

- **Reviewed conditions to body coverage (2026-10-31, unreleased, offline verified):** the
  authorized MemConflict follow-up used three DeepSeek requests, about 3 minutes 14 seconds,
  without new reading, retry, search or delivery. Chinese and top-3 improved, but macro-averaging
  and query-time history were translated into the claim ledger and omitted from the body.
  The batch stopped before MemGuide; this is not a two-paper quality pass.

  The shared writer now requires references to reviewed method/input/measurement context in
  the relevant prose. Final review must explicitly confirm that those conditions are explained,
  not merely cited. Missing coverage stops before public rendering, without another call or
  appended fact list. Eleven new cases and four additional production-entry cases cover these
  boundaries; full Python: 1,705 passed, two existing opt-in frozen tests skipped.

  The method summary is still incompletely anchored in the saved Reader output. It is not
  silently split, reapproved or invented; writer input and findings expose that gap. The
  new ignored comparison is an editorial offline control, not fresh model output. Real
  automatic writing quality against the new contract remains pending. No App, real configuration,
  original report or package was changed. See the
  [coverage repair and evidence boundary](chinese-publication-history.md#reviewed-conditions-must-reach-the-body-offline-repair).

- **Method/condition fact chain and Chinese writing (2026-10-31, unreleased, offline only):**
  factual-only Chinese readings now project existing anchored method/evaluation context into
  the same candidate ledger, with source-scoped stable IDs and origin metadata. Local evidence
  checks, factual review and exact final-language review remain mandatory. Default/legacy
  conversion is unchanged; no new pipeline, model stage, App field or renderer is added.

  Fixed literal `top-3` versus `K=3` matching in retrieval context without accepting wrong K,
  other equal-number parameters or model suffixes. The writer contract puts claim IDs only in
  structured support fields, uses Chinese for ordinary descriptions and asks for grounded
  method flow plus comparison conditions. It does not rewrite or strip prose after approval.

  Two-paper offline controls compare unchanged real reports against explicitly human-edited
  source-bound targets. K=3, macro-averaging, history restrictions and method steps pass the
  production contracts with synthetic reviewer/writer responses; these are not fresh real-model
  decisions or proof of automatic writing improvement. Broad unanchored method context remains
  blocked, and original results/PDFs are unchanged. Added 22 regressions include both daily and
  single-paper production entries. Full Python: 1,690 passed, two existing opt-in frozen tests
  skipped at that checkpoint. The later real attempt failed condition coverage, as recorded above. See
  [implementation and evidence boundary](chinese-publication-history.md#method-conditions-and-chinese-writing-offline).

  The preceding final-review-only live follow-up is the baseline: one DeepSeek HTTP request,
  about 76 seconds, 33 claims and 11/11 unchanged paragraphs retained instead of 2/11. It did
  not regenerate writing. A local auxiliary-serialization failure was retained and completed
  offline without another request. No new live service/key access, App change or delivery
  occurred in the current offline slice.

- **Verifier claim-reference input repair (2026-10-31, unreleased, offline verified):** a
  fresh v2 batch used the shared schema-capable Reader and completed MemConflict's four stages
  with one Codex start and three DeepSeek HTTP requests, about 7 minutes 41 seconds. JSON
  structure passed, but final review confused stable IDs with filtered list positions
  (`c13` at position 12, `c37` at 33). Two of eleven paragraphs survived; approved-fact
  fallbacks preserved information without a readable, complete explanation. The batch stopped
  at report completeness, before MemGuide. This is not a two-paper or v2 quality pass.

  Verifier input now includes explicit source-scoped ID/index references beside each claim
  and structured per-paragraph support records, replacing parallel ID/index arrays. No suffix
  guessing, renumbering, approval override, new call or response-interface change is introduced.
  Fourteen added offline regressions cover filtering/reordering, same IDs in different papers,
  missing/duplicate/rejected support, legacy IDs and unchanged historical rejections. Replaying
  the original feedback still keeps two paragraphs and drops nine; fixtures are not new semantic
  approvals. Full Python regression: 1,668 passed, two existing opt-in frozen tests skipped.
  At that checkpoint, improved final-model decisions and coherent two-paper reports remained
  pending; the later single-paper final-review observation is recorded above. Originals, App
  and real configuration are unchanged. See
  [batch result and repair boundary](chinese-publication-history.md#stable-claim-references-and-stopped-shared-schema-batch).

- **Codex Reader schema integration (2026-10-31, historical offline checkpoint):** local
  credential-free help for CLI `0.166.0-alpha.5.1` confirms `--output-schema`. The shared
  Reader passes the complete single-paper schema per call; factual-only output requires an
  empty explanation object. Writing, Verifier and knowledge tasks do not inherit it. The full
  JSON example now shows typed experimental observations and matching support IDs. Schema
  bytes count toward input planning, and schema digests isolate caches without clearing them.

  This follows a real batch stopped on its first Codex answer: extra root closers plus string
  observations; one Codex start, zero DeepSeek HTTP, no Chinese writer/final review/MemGuide.
  The original result remains unchanged. Both failures remain rejected; constrained failures
  do not trigger JSON repair or an unconstrained fallback. Offline process/argument/cache and
  strict-parser regressions cover the new path, with no new dependency or App/config change.
  At that checkpoint, actual service enforcement and v2 report quality were still pending
  a fresh authorized batch using the shared path, not the old custom launcher. The later
  shared-path format success and incomplete report are recorded above; quality remains open. See
  [Codex schema scope and limits](reader-output-reliability.md#codex-reader-schema-integration-offline).
  Validation: 1,654 Python tests passed, two existing opt-in frozen tests skipped; 11 focused
  schema cases, Ruff/privacy/diff passed. No live model, credential, App or Git publication action.

- **Fact retention and experiment explanation v2 (2026-10-31, unreleased, offline only):**
  Chinese atomic-claim daily/single-paper entries now review facts before composing prose,
  combine Chinese fact translation and writing, then review exact final Chinese. This reuses
  the existing pipeline; no App or model-route change. The single-paper core stays at four
  calls, but a second full-source review may increase token cost. Existing summary, quote-repair
  and optional figure-localization calls are not included in that count.

  Exact-text/source-bound fact decisions and a separate fact ledger prevent prose rejection
  from erasing independent facts. A narrowly scoped public fallback reuses final-approved facts
  referenced by dropped paragraphs without rewriting or approving that prose. Same-output replay
  restores MemConflict's 12-user condition; missing MemGuide observations are not invented.
  Experimental records now preserve conditions, metrics, subject/value observations, comparison
  scope, uncertainty and source labels/quotes. Original PDF fingerprints do not imply vision
  access: chart-only ambiguities remain unresolved. The existing Chinese writing contract is
  used in the combined writer. No topic-specific gold answer is added to production prompts.

  Two-paper offline reports include the historical real baseline, unchanged-output policy replay,
  a clearly labelled human-edited writing control, and original PDF pages. Controlled approvals
  are test inputs, not live semantic acceptance. Original reports/PDFs/configuration are unchanged;
  no credentials, live requests, App build, delivery or Git publication are involved. Real v2
  quality remains pending one unified model/parameter/budget confirmation. See
  [scope, evidence and limitations](chinese-publication-history.md#fact-retention-and-experiment-explanation-v2-offline).
  Validation: 1,643 Python tests passed, two existing opt-in frozen tests skipped; final focused
  checks passed 70 tests. Ruff/privacy/diff and offline comparison-page layout/image checks passed.

- **Full-source Chinese composition and real comparison (2026-10-31, unreleased):**
  the shared Chinese daily/single-paper path separates Reader factual extraction from
  paragraph composition, then reviews actual final Chinese against full sources. The writer
  uses explicit same-paper support IDs and a complete nested JSON example, without internal
  diagnostic payloads or inferred approvals. Existing prose/history stays compatible.

  The bounded batch produced MemConflict reports using NVIDIA GLM, DeepSeek and Codex
  readers, plus a DeepSeek JSON-mode MemGuide report. It made 18 HTTP requests and one actual
  Codex model task; a separate local Codex startup failed before reaching the model. Kimi
  returned 404. DeepSeek also produced malformed normal-mode JSON: this is not a GLM-only
  defect. Saved successful stages were reused, not reread. No search or delivery occurred.

  Explicit Python JSON-object mode is cache-isolated and rejects invalid output; default
  behavior and actual configurations remain unchanged. This is not an App format switch.
  Advisory context estimates never truncate paper input or waive service/output limits.
  A real `zero` to `0` quantity false positive was repaired without sorting values or
  weakening units/order checks. Final review caught source contradictions and scope errors.

  **Still open:** mixed-paragraph rejection can hide valid details from the main body;
  experimental-result coverage varies; extracted chart/table layout and even Verifier
  reasons can remain ambiguous. No universal model ranking, complete manual fact audit,
  independent experiment replication or guaranteed accuracy is claimed. 1,619 Python tests
  passed, two opt-in frozen tests skipped; Ruff/privacy/diff checks passed. No installed App,
  font, package, real configuration, original report, Release or Git publication changed.
  See [layered findings and real acceptance](chinese-publication-history.md#latest-complete-slice).

- **Chinese translation invariants, binding and fail-fast repair (2026-10-31, unreleased):**
  the authorized MemConflict-first batch stopped after four requests, before final Chinese
  verification; MemGuide never started and no final public report passed. Offline replay
  identified and removed eight quantity-check false positives caused by month/year dates,
  reference placement, explicit parameter/value phrasing and Chinese unit/approximation forms.
  Values are not sorted or treated as an arbitrary set; changed signs, units, reference
  identities and parameter/result bindings remain rejected. Translation never grants approval.

  Fresh Reader explanations now require explicit, unique, known atomic-claim IDs before
  later processing. The real response's eleven unbound paragraphs stop without another
  binding-repair call; old records remain readable without guessing IDs or approving prose.
  Required body-localization failure now stops the remaining body/display calls and final
  review. Production daily/single-paper and multi-paper regressions cover this boundary.

  Added 46 regressions; 1,583 Python tests, Ruff, privacy and diff checks passed; two existing
  opt-in frozen-engine tests remain skipped. Original results and unrelated pending work are
  retained. This was offline: no service/key access, App/package update, delivery or Git write.
  The real Reader still made a ranking error, and final Chinese research-quality acceptance
  remains open; isolated translation replay is not a live Reader/Verifier success.
  See [current result, repair scope and remaining acceptance](chinese-publication.md).

- **Final Chinese publication and App handoff (2026-10-30, unreleased):** daily and
  single-paper paths now localize candidate claims/paragraphs before the existing one
  Verifier call. It reviews actual final-language text against full original sources;
  English analysis is preserved separately. Missing or invalid required translations
  stop Chinese publication, not silently substitute English. Originals and candidates
  are retained for audit; claim identity, evidence and non-promoting decisions stay enforced.
  Figures are extracted after review. Optional Chinese figure captions can add one
  display-translation request, not another review call, and must be included in future budgets.

  The source App now stores/edits exact-model capacity declarations and passes real
  Swift-encoded JSON through the strict Python configuration loader. Unknown capacities
  remain unknown; no defaults or real settings are guessed/migrated. Existing beta/App
  binaries are unchanged. Stable capacity errors have actionable localized explanations.

  The two-paper comparison uses saved full sources/history plus explicitly human-curated
  Chinese candidates and offline reviewer fixtures. It illustrates readable methods and
  correct experimental boundaries through production publication and native decoding;
  it is not a newly measured automatic Reader/Verifier improvement. Three false-positive
  historical assertions are withheld in the editorial control; six source-backed context
  candidates and one expanded source quotation are clearly identified as fixture edits.
  Real-model quality and installed-App interaction remain unverified by this offline slice.
  See [integration, comparison provenance and next complete acceptance](chinese-publication.md).

  Fresh local review found two issues: untranslated fallback content could still appear in
  a successful Chinese result, and Swift accepted padded budget keys that Python rejects.
  Both were reproduced, fixed and covered by positive/negative regressions. Manual settings
  interaction remains pending; there was no real research, key lookup, delivery or Git write.
  Verification: 1,537 Python tests passed, two existing opt-in frozen E2E tests skipped;
  the full Swift suite passed 405 tests. Two generated-artifact integration checks were
  explicitly enabled and passed, including native report decoding and actual Swift-to-Python
  configuration conversion. Ruff, privacy, diff and offline desktop/narrow layout checks
  passed. Original 5,815 protected saved files, unrelated pending work, HEAD and index
  remain unchanged. These counts do not measure scientific reading quality.

- **SSE in-band error diagnostics (2026-10-30, unreleased):** the shared decoder/provider
  preserves only scalar error `code`, `type`, `param` and a bounded redacted message.
  Known request keys are removed before truncation; reasoning, raw events, answer deltas,
  nested model/request bodies and active terminal controls are excluded. Exact recognized
  codes distinguish a provider-reported schema rejection from authentication, rate-limit,
  quota and service errors; absent/unrecognized codes remain unclassified. Schema wording
  or a schema-looking parameter is not sufficient. Failure, retry and cache behavior is
  unchanged, and the production paper failure artifact retains the safe fields.

  Offline synthetic regressions verify the new path; they do not reconstruct the discarded
  NVIDIA error object. The authorized MemGuide batch remains stopped after two probe requests:
  its valid-schema probe conformed, but the invalid-schema probe ended with an unclassified
  stream error. No Reader, Verifier or final public body was produced by that batch.
  Old results and frozen request manifests remain unchanged. The shared-code change invalidates
  their old code fingerprints; a later acceptance needs a new freeze and explicit authorization,
  including updating its recorder allowlist. No service, key lookup, App change or rerun is
  part of this offline diagnostic repair.
  Verification: 1,508 Python tests passed, two existing opt-in frozen E2E tests skipped;
  the focused transport/response suite passed 151 cases. Ruff, privacy and diff checks
  passed. Local read-only review found no remaining issue in this change; 24 protected
  acceptance files, unrelated pending work, HEAD and index remain unchanged.

- **Single-paper structure and paragraph review (2026-10-30, unreleased):** canonical JSON
  Schema is prepared for explicit use on a dedicated OpenAI-compatible Reader instance;
  default requests/routing are unchanged and hosted GLM enforcement remains unconfirmed.
  Strict singleton parsing still rejects the real two-reading failure without merging it.
  Reader evaluation conditions retain source anchors and are proposals, not public facts.
  Daily/single-paper paths send complete source-addressed texts and exact paragraphs to the
  existing Verifier call. Its exact model needs a sufficient `reader_contexts` budget too;
  missing/insufficient capacity stops rather than clipping or splitting. Token cost grows,
  not review-call count. Explicit paragraph approval is bound to exact prose and unique
  same-paper approved claims, then rechecked at composition. Missing, duplicate, rejected
  or stale decisions use verified-claim fallbacks. Originals remain available for review.

  Positive/negative offline controls and saved two-paper replay test delivery/publication,
  not new model judgments. Translated prose does not inherit English approval; coherent
  independently reviewed Chinese paragraphs, actual Verifier contradiction detection and
  endpoint schema enforcement remain pending. No live calls, credential access, App changes,
  package updates or delivery are included. Original reports/results and unrelated pending
  work are preserved. See [current contract and limitations](reader-output-reliability.md).
  Verification: 1,474 Python tests passed, two existing opt-in tests skipped; the private
  two-paper replay passed two additional cases. Ruff, privacy and diff checks passed.
  Read-only review identified a changed-reading identity bypass; the reproduced regression
  now checks both approved prose and same-paper claim fallback. Original 47 protected
  input/result/report files, App sources, unrelated pending work, HEAD and index are unchanged.

- **Complete Reader input or explicit stop (2026-10-30, unreleased):** the shared
  Python Reader now sends all available extracted text, including page markers,
  references and appendices. The fixed 24,000-character selection has been removed.
  Exact-model context/output/overhead declarations gate every request, including schema
  repair, before cache/provider access. Unknown capacity or an over-limit estimate stops
  the run and preserves failure records; there is no excerpt fallback or automatic split.
  UTF-8 byte-based input estimates are conservative planning values, not tokenizer counts
  or guarantees of remote acceptance. Codex takes UTF-8 stdin rather than a large argv.

  Offline saved-input acceptance covers both complete MemConflict (116,752 characters)
  and MemGuide (74,344 characters), identical-request cache reuse, and zero Reader calls
  for unknown/insufficient capacity. Historical responses exercise parsing/evidence flow,
  not new semantic reading. No actual model capacity is inferred from synthetic budgets.
  App budget schema/settings integration is now covered by the final-language slice above;
  live full-input quality remains pending;
  old configurations without explicit declarations intentionally stop at Reader. Real
  configurations, App/package, original reports and caches are not changed. See
  [current contract and historical comparison](reader-input-evidence.md).
  Verification: 1,435 Python tests passed, two existing opt-in tests skipped; the private
  saved-two-paper acceptance passed two more cases. Ruff, privacy and diff checks passed.
  Review regressions preserve a preceding attempt when repair is blocked and include
  Anthropic's unchanged effective output cap. Original 31 files, App/bridge, unrelated
  pending edits, HEAD and index are unchanged; native/live full-input acceptance is pending.

- **Earlier bounded-input/table-evidence slice (superseded input selection):** section-aware,
  source-addressed excerpts replace whole-page prefix sampling while retaining the source
  character budget. Coverage reflects retained material and records omissions/truncation;
  daily and paper pipelines save the actual selected packet before reading, including failures.
  Literal table context preserves headers and bounded source fragments; simple column checks
  reject wrong-metric values, lowercase-label bypass and cross-block header reuse. Ambiguous
  layouts are not reconstructed. Reader/Verifier instructions distinguish input gaps, complete
  comparison support and unresolved source conflicts; no new model stage or retry is added.

  Fixed real-paper replay and synthetic layouts establish code/data-flow behavior only.
  Important input gaps and selection trade-offs remain, and saved verifier decisions do not
  prove the revised prompts produce better judgments. Unverified narrative is not restored.
  No service, credential, App/package, delivery or Git publication operation is included.
  See [implementation boundaries and offline acceptance](reader-input-evidence.md).
  Verification: 1,415 Python tests passed, two existing opt-in tests skipped; Ruff, privacy
  and diff checks passed. Both reproduced review findings were fixed and independently
  rechecked. The original 31 saved input/report files and unrelated pending work are unchanged.

- **Reader-to-report offline audit (2026-10-30, unreleased):** two saved real papers and
  their historical Reader/Verifier records were replayed through production components;
  the original translation response was unavailable, so normalized saved translation fields
  were used, not presented as an exact historical wire replay. Shared fixes cover quantity
  signs/units/scales and Top-K counts, structured translation fields, invalid/duplicate/missing
  translation indices, retained untranslated audit paragraphs, malformed verifier indices,
  and named appendix headings incorrectly left in reference-continuation state. Prompt
  instructions and model routes are unchanged; appendix eligibility can change future packet
  selection, not the meaning or quality of saved responses.

  The content audit found unresolved paper-internal numeric conflicts accepted by the historical
  verifier, omitted experimental conditions, useful evidence lost to conservative table guards,
  and fragmented claim-only public prose. At that audit, bounded input was not the complete
  paper; broad role coverage did not guarantee important passages were retained. The new
  full-input contract supersedes that selection, not the unresolved semantic quality issues.
  Fixed-response replay has 79 public claims versus 85 historically; this is not a quality score.
  No new model/search/secret access, App build or delivery was performed. Original reports,
  prompt instructions, App sources, HEAD and index are retained. See the
  [audit scope, repairs and remaining quality work](reader-chain-audit.md).
  Verification: 1,386 Python tests passed with two existing opt-in tests skipped; 111 focused
  tests passed. Ruff, privacy and diff checks passed; read-only review findings were fixed and
  rechecked. The two reports still need better input coverage, table-context binding and
  semantic contradiction handling before a new live quality acceptance can establish improvement.

- **Shared model-call audit (2026-10-30, unreleased):** offline review confirms streaming
  remains opt-in, omitted/false streaming settings share the same request and cache identity,
  and endpoint, output budget, thinking/effort and streaming changes separate cached answers.
  Legacy Codex cache behavior is unchanged. The intentional OpenAI-compatible endpoint-identity
  migration still causes old entries to miss; documentation now distinguishes that migration
  from the default-disabled streaming option.

  Three additional boundary cases were reproduced and fixed: malformed non-streaming UTF-8
  no longer becomes a successful answer with replacement characters; excessive JSON nesting
  becomes a standard provider failure rather than an uncaught recursion error; incomplete HTTP
  bodies no longer contribute text excerpts, even without a recognizable JSON envelope.
  Byte counts and coarse failure states remain available. Invalid encoding/JSON does not retry,
  cache or enter reader repair; transient disconnects retain the existing one-retry limit.
  A final diagnostic privacy regression also prevents endpoint URL usernames/passwords from
  appearing in the failure hostname, for both streaming and non-streaming requests.

  Closeout verified this source slice independently of the pending Reader, evidence, translation,
  composition and relevance work: 1,178 isolated Python tests passed, with two existing opt-in
  tests skipped. Separately, the combined working tree passed 1,336 full Python tests, also with
  two skips. The full runs blocked network and real Keychain access explicitly.
  An additional offline daily-path regression covers both streaming and non-streaming reader
  and verifier responses through the existing public draft. The pipeline diagnostic test now
  asserts that partial model text is absent; unrelated verifier-test changes are excluded.
  Ruff, privacy and diff checks passed. No real service, credential access or package update was
  used for closeout. This source work does not update installed Apps or prove live endpoint
  availability, factual correctness, revised-reader prompt quality or parity between models.

- **Single-paper evidence disclosure (2026-10-30, unreleased):** ordinary reading now
  starts with the bottom “Verified claims & evidence” section collapsed. A native disclosure
  keeps every saved claim, quote and source link available. Opening a different paper resets
  the section; explicit evidence navigation from the ledger, graph or chapter menu reveals
  it before using the existing layout-aware scroll path. No report, research, evidence gate,
  delivery rule or persistent setting changed.

  A separate candidate, using the existing local signing certificate and an isolated
  read-only workspace, opened both saved comparison reports. Actual native clicks verified
  collapse, expansion and re-collapse; Chinese and English screenshots retain the original
  report text. Automated native-layout tests cover both languages, and existing evidence
  navigation tests still pass. Chapter-menu keyboard input and VoiceOver remain manual
  acceptance items; incomplete automation of the menu is not a passed input test.
  Pre-commit review also identified a deferred evidence jump overriding a newer chapter
  selection. A failing offline navigation regression reproduced the stale target; the fix
  clears it before the new direct jump. Rapid chapter selection during image loading still
  needs manual input acceptance; the earlier candidate predates this additional fix.
  Verification at the offline acceptance checkpoint: 396 Swift tests passed. Privacy,
  bundle/signature and diff checks passed. Original
  reports, previous Apps and normal configuration remain unchanged. No model/search request,
  secret value access, upload or delivery was performed during acceptance. This change remains
  unreleased; publication does not complete the pending manual checks.

- **Conservative public explanation fix (2026-10-30, unreleased):** shared public composition
  no longer treats approved claim IDs as paragraph approval. Daily reports and single-paper
  briefs use the existing verified-claim section fallbacks; unsupported claims remain excluded,
  and sections without approved material stay empty. No semantic keyword heuristic, new model
  check, schema repair, UI setting or extra request was added. Original explanations and IDs
  remain in the existing reading audit records, unchanged by public rendering. Localized public
  claims keep the same gate; source quotes remain untouched.

  The four previously expected failures are now ordinary passing regressions. Offline daily
  and paper pipeline tests also verify original-prose retention, public exclusion and unchanged
  reader/verifier call counts. Old report files and the saved GLM comparisons are not rewritten.
  NVIDIA hosted-GLM constrained JSON support remains unconfirmed; this fix does not make the
  malformed saved answers valid or establish live reader quality. See
  [reader reliability boundaries](reader-output-reliability.md).
  Verification: 1,328 Python tests passed, two existing opt-in frozen-engine tests skipped,
  no expected failures. Ruff, privacy and diff checks passed; 19 saved input/result files
  remain unchanged. No live service, credential access, App/DMG build, commit or push occurred.

- **Reader syntax / explanation-support diagnosis (2026-10-30, pre-fix checkpoint):**
  [Layered diagnosis and proposed fix](reader-output-reliability.md) separates transport,
  JSON shape and semantic support. A later authorized full-envelope GLM check completed one
  shared-streaming request in about 438 seconds with `stop` and the requested endpoint-reported
  model, but fragmented explanation objects and a missing reading-object close still made the
  answer invalid JSON. No accepted reading, verifier, translation or delivery resulted; usage
  was unavailable. Its saved results remain intact. This supersedes the earlier checkpoint's
  pending real-envelope acceptance; the clarified prompt has now been tried and did not pass.

  Offline synthetic fixtures preserve both syntax errors without copying private run data.
  Strict rejection, valid neighboring structure, exact SSE concatenation and the daily failure
  path are covered. Separately, a valid synthetic reading reproduces approved experiment IDs
  incorrectly authorizing unrelated background prose in the public gate, daily Markdown,
  WeChat HTML and single-paper brief. Four strict expected-failure cases track this **unfixed**
  publication gap; they execute and also fail as expected under `--runxfail`. Do not call them
  passed safety checks or claim the malformed live answer was published.

  Public NVIDIA docs describe general NIM schema-guided generation, but the dedicated hosted
  GLM-5.3-Flash reference does not establish those parameters for this endpoint. Support remains
  unconfirmed, not proven absent. This slice only adds tests and documentation; production
  validation, prompts, App, configurations and saved model outputs are unchanged. No model or
  credential access, automatic repair, weaker evidence checks, stage, commit or push is included.
  Verification: 1,322 Python tests passed, two existing opt-in frozen-engine tests skipped and
  four known-defect cases xfailed. Ruff, privacy scan and diff checks passed; all 19 checked
  saved input/result files remain unchanged. These results do not establish publication safety.

- **Complete reader JSON envelope (2026-10-30, unreleased):** the prompt now includes one
  complete example generated by the JSON encoder: a root object containing a single-item
  `deep_readings` array and a sibling `unsupported_or_rejected_claims` list. The example covers
  analytical fields, atomic claims and explanation support IDs; placeholders are not evidence.
  Valid older object-valued and unwrapped readings remain readable. Empty/multiple readings and
  top-level arrays cannot silently become a first-item success. Malformed JSON remains rejected;
  no missing-brace completion or partial-reading recovery was added. Syntax errors report line
  and column without including response text. Existing model repair-request policy is unchanged.

  The latest separately authorized shared-streaming check made one HTTP request with the revised
  prompt and the same saved 19-page input. Transport completed in about 371 seconds, but the
  answer closed its reading array before closing the reading object and failed JSON parsing.
  This is not an accepted reading or a successful reading-quality comparison. The requested GLM
  model is recorded; endpoint-reported model information was not retained for this failed parse.
  A minimized, synthetic-content fixture preserves this failure shape. Offline daily-path tests
  confirm it cannot produce public claims or reach the verifier; English/Chinese prompt examples
  parse, while their placeholder quotes remain ineligible. Replay still rejects the original
  failed answer and reads the older valid answer; all ten checked saved input/result files are
  unchanged. Real model compliance with the clarified envelope remains untested. This repair
  includes no service/key access, real configuration change, App/DMG build, stage, commit or push.
  Verification: 1,305 Python tests passed; two existing opt-in frozen-engine tests remain skipped.
  Ruff, privacy scan, diff checks and local read-only review passed. The new envelope suite
  contributes 13 cases, including the production daily failure path with fake external IO.

- **Optional shared OpenAI-compatible streaming (2026-10-30, unreleased):** `stream: true`
  opts a provider instance into bounded SSE reception; default/explicit false leaves existing
  requests and cache identity unchanged. The strict boolean field is passed through shared config
  and routing, without new App controls, wire fields, model defaults or route changes. A separate
  SSE decoder assembles only final-answer deltas into the existing completion/reader contract.
  Success requires a normal terminal choice and DONE; malformed/incomplete streams, output limits,
  refusals and tool requests do not become successful cached answers. Enabled streaming has its
  own cache identity; old cache entries remain intact and are not silently used as transport proof.

  The existing single transient-disconnect retry and remaining time budget are retained; no new
  retry/fallback layer was added. Each streamed read uses the remaining deadline, with cooperative
  cancellation before/after reads and in backoff. The small CPython HTTPResponse socket-timeout
  adapter is tested with the standard library's HTTPResponse and SocketIO over in-memory HTTP
  chunked data, without a real connection. A blocked read still depends on its timeout and the
  existing process-group cancellation; this is not an instantaneous socket-interruption claim.
  No thread, idle poller, dependency, token-by-token UI or production configuration change was added.

  Offline coverage includes split UTF-8 and line endings, multiline SSE, completion/error states,
  bounded events/answers, cancellation, deadlines, unchanged retry counts, cache isolation and
  no reasoning/body-fragment leakage. The production daily-path test consumes a streamed reader
  response, then uses the existing verifier and renderer to produce a valid public draft with
  fake external IO. Verification: 1,292 Python tests passed; two existing opt-in frozen-engine
  tests remain skipped. Ruff, privacy and diff checks passed. Local review also added regressions
  for excessive JSON nesting and decoding time consuming the original call deadline.
  No live model/search service, real credential, historical report rewrite, App/DMG update,
  stage, commit or push is included. Revised-prompt quality and real streaming compatibility
  remain pending separately authorized acceptance; the previous private GLM control is not a
  post-integration product/live acceptance result.

- **Attribution and method-table anchor repair (2026-10-30, unreleased):** ordinary
  attribution compounds such as `Author-reported`, `Author-cited` and `Self-reported` no longer
  become required named entities. Claim text, real method/model names, numeric requirements and
  independent-verifier policy are unchanged; attribution is not evidence of scientific validity.

  Method comparisons now require each named method's own quoted table row instead of requiring
  every method name in every row. Values are checked against the corresponding quoted row for
  explicit comparison clauses, including values before method names and lowercase baseline labels.
  Multirow quotes use the same checks rather than bypassing row validation. Swapped method values,
  missing quoted method rows and ambiguous bindings remain rejected. Category-only tables keep
  their existing checks; this is not a new category, column-metric or causal-reasoning validator.

  Offline regression exercises the production daily pipeline through the public draft, not just
  helpers. Saved GLM-answer replay changes exactly two local candidates (`c16` and `c30`) from
  unsupported to locally eligible, from 34 to 36; no independent verifier ran. The eight saved
  input/result files checked by SHA-256 remain unchanged. This is not a regenerated or newly
  verified report, a live model quality result, or evidence that other rejected claims are valid.
  App code, fonts, real configuration and historical reports are untouched. No service/key access,
  delivery, App/DMG build, stage, commit or push is part of this slice.
  Verification: 1,233 Python tests passed; two existing opt-in frozen-engine tests remain skipped.
  Ruff, privacy scan and diff checks passed. Local code review covers the row-selection and
  method/value failure boundaries; no external review service or live verifier was used.

- **Reader output contract and explicit output budget (unreleased):** the parser merges inner
  and outer rejected judgments in that order, removes identical duplicates and retains unsupported
  status. This fixes dropped outer-response audit records without changing public eligibility.
  The prompt no longer requests unused perspective questions or redundant global evidence indexes;
  legacy indexes remain readable. Analysis is concise, explanation sections need not be filled,
  and atomic claims, exact evidence, support IDs, experimental conditions and caveats are retained.
  A live response also exposed prose strings in note-list fields: the parser now preserves each
  as one unchanged entry, rather than silently dropping limitations, future work or critique.
  This normalization does not split prose or create additional public claims.

  OpenAI-compatible providers accept optional positive-integer `max_tokens` through shared config
  and routing. An explicit value is included in cache identity; omission/null preserves the
  previous request and identity. No arbitrary payload framework, App setting, production streaming
  support, model switch or automatic budget retry was added.

  Prior single-paper checks had different outcomes: Nemotron returned HTTP 200 with
  `finish_reason=length` at its 32,768-token completion budget; GLM returned HTTP 504 before the
  local 900-second limit. Neither produced a complete accepted reading. GLM's specific timeout
  origin remains unresolved; the Python process used the configured local proxy. These observations
  are not proof of poor model reading quality, an OpenCode conflict, or a fixed NVIDIA gateway limit.
  A separately authorized streaming control completed the same frozen old request in about
  446 seconds: headers at 35 seconds, first answer content at 261 seconds, HTTP 200 and normal
  `stop` plus stream completion. The endpoint reported the requested GLM model. Only one request
  ran; the explicit-proxy-bypass control was not needed. No usage was returned, so token/billing
  quantities remain unknown. This narrows the issue to the long-response handling/waiting path;
  temporal load differences remain possible, and the exact gateway/proxy cause is not proven.

  The answer contains 46 atomic claims plus 10 rejected audit records; 34 claims remain eligible
  under local checks, not independent verifier approval. Partial evidence/atomicity issues remain,
  and the stricter all-claim explanation gate is retained. Five scalar note fields were recovered
  by offline parser replay without changing the atomic claims or local eligibility. The revised
  prompt has not had a live quality comparison. No production streaming, App/DMG update, research
  rerun, search, translation, verification, delivery, stage, commit or push was performed here.
  Offline regression passed: 1,205 Python tests; two existing opt-in frozen-engine tests remain
  skipped. The private streaming diagnostic passed 26 offline guard tests. Ruff, privacy and
  diff checks passed; installed Apps and release packages have not been updated by this slice.

- **Model response validation and endpoint-cache isolation (2026-10-29, unreleased):**
  the shared OpenAI-compatible provider rejects missing/blank/non-text answers, output-limit
  completions, content filtering/refusal, unsupported tool calls and unknown finish reasons.
  Valid text with a missing/null finish reason remains compatible, with completion status unknown.
  Response-contract failures use existing provider errors, without transport/schema retries or
  cache writes. Malformed JSON and partial model-response diagnostics omit model text/reasoning;
  bounded, redacted HTTP error diagnostics and existing disconnect retries remain available.

  `ModelResponse.model` remains the requested model. Optional `reported_model` and `finish_reason`
  metadata describe only what the endpoint returned; missing/invalid or absent cached metadata
  stays unknown. No provider-probe or App wire schema changed, and these fields do not independently
  prove the server's actual implementation.

  The OpenAI-compatible cache identity now includes a SHA-256 digest of the full endpoint alongside
  thinking/effort. Old entries without endpoint identity are preserved but not reused; the next
  explicitly authorized run can incur cache misses and additional model cost. The generic cache
  format and Codex identity are unchanged, so existing Codex reading entries remain usable.
  No endpoint URL, credentials or request body was added to cache records.

  Offline regressions cover response classification, one-request failure/no cache write,
  reader JSON-repair suppression, server-model provenance, endpoint/path/query isolation,
  inference settings, retained old entries and Codex cache hits without command execution.
  Full Python regression passed: 1,178 tests; two existing opt-in frozen-engine tests remain
  skipped. Ruff, privacy scan and diff checks passed. This slice makes no live model/search call,
  credential read, report regeneration, delivery, App/DMG rebuild,
  stage, commit or push. The NVIDIA long-request HTTP 504 remains unresolved; earlier short-prompt
  success is not long-paper acceptance, and no production reader was switched.

- **Experimental evidence and HTTP diagnostics repair (2026-10-29, unreleased):**
  fixed numeric-token extraction for observed PDF layout forms such as `23.8pp`, `Setup.170`
  and `0 .96`, without accepting changed values or percent/percentage-point substitutions.
  Evidence context stops at detected section, table/figure-caption and page boundaries.
  Source-matched context of at most 1,200 characters per anchor now accompanies the original
  short quote into verifier input; original quotes and the all-claim paragraph gate are retained.
  Best-of-N rounds/runs/trials are recognized as trial selection, not an unqualified superiority
  claim. Other unattributed superiority claims still require review.

  Offline replay of the saved real reader output resolves the six previously blocked key
  experiment claims without another model request. This establishes local anchor eligibility,
  not new real-verifier approval or a regenerated report. A fake daily-pipeline regression checks
  context delivery through verifier input to public draft output. Full Python regression passed:
  1,135 tests; two existing opt-in frozen-engine tests remain skipped. Ruff and privacy scan passed.

  The prior real comparison batch completed one Memory report with Codex reader and DeepSeek
  verifier: four public deep reads and 112 supported claims. NVIDIA passed its JSON probe, but
  its first long-paper request returned HTTP 504; the batch stopped, with no GLM self-verification
  or semantic-query report. This was before the present repair, not post-fix live acceptance.
  HTTP failures now record elapsed time, request byte count, available output settings and an
  allowlist of bounded, redacted response headers. Error-body reads are bounded. No retry policy
  changed. The old 504 record lacks upstream identifiers, so its gateway/provider/proxy cause
  remains unresolved; increasing the local timeout is not an established fix.

  This slice made no live model/search request, credential read, delivery, App/DMG rebuild,
  report rewrite, stage, commit or push. New live verification requires separate authorization.

- **Public-content and quote reliability repairs (2026-10-29, unreleased):** explicit
  mismatched source URLs no longer fall back to paper titles when binding claims. Invalid or
  omitted verifier decisions cannot retain publication eligibility or count as completed reviews.
  Changed numeric display translations fall back to original text with audit warnings; this
  checks numeric forms and common units, not translation meaning or scientific correctness.
  Reader validation and anchor repair now share a literal quote matcher that preserves numeric
  punctuation and maps whitespace/case-folded matches back to original offsets and pages.
  Offline regressions cover altered decimal/percent/sign/ratio evidence, separated numbers,
  PDF hyphenation, repeated whitespace, Unicode case folding and public draft output.

  Full Python regression passed: 1,110 tests; two existing opt-in frozen-engine tests remain
  skipped. The separate local acceptance guard/input suite passed 37 tests without external
  access. The temporary semantic-query input now independently requires LLM context, semantic
  operations and query-processing context. Replay retained the 30 original report/history files
  unchanged. Existing LightMem identity uncertainty remains unresolved; no alias merge was made.
  These are offline source/input checks, not GPT reader acceptance. No further paid batch,
  credential access, App/DMG rebuild, delivery, stage, commit or push was performed by this slice.

- **Custom-topic relevance repair (2026-10-29, unreleased):** shared source relevance now accepts
  custom concept groups using all positive groups, with alternative aliases inside each group.
  Negative matches still block acceptance. Existing built-in/generated context/mechanism/evaluation
  profiles retain their prior combination and benchmark-anchor behavior; memory benchmark aliases
  cannot bypass a custom topic's required groups. No public config/wire fields, source-quality
  thresholds, reader/verifier prompts, renderer or App UI changed. See the
  [matching contract](usage.md#topic-relevance-rules-unreleased-source).

  A separately authorized real batch passed one Codex `gpt-6-luna/xhigh` JSON probe and one
  DeepSeek `deepseek-flash` JSON probe, then stopped on an empty Memory deep-read pool. No actual
  paper reading or claim verification ran, and semantic query processing never started. The
  temporary input used `memory` instead of the existing profile's `memory_mechanism` key. This
  preparation error was distinct from the shared gate's rejection of arbitrary custom group names;
  neither establishes a Codex failure or a paper-quality result.

  The corrected temporary inputs remain local. Offline replay of the 62 saved sources gives
  57 lexically relevant papers and 46 ranked candidates rather than zero, with a four-entry cap.
  This is selection eligibility, not four accepted reads or proof of topical quality. Two selected
  LightMem entries from different hosts have closely matching titles and need identity review
  before another live reading; do not count them as independently reviewed papers or change
  deduplication rules by guesswork. Semantic-query positive/negative fixtures pass, but there is
  still no real semantic-query discovery or report acceptance. Keyword matching does not establish
  semantic understanding, full-text availability or supported claims. Existing report/history
  artifacts and real configuration are unchanged; the App/DMG/Release were not rebuilt.

  Full Python regression passed: 1,062 tests, with two existing opt-in frozen-engine tests skipped.
  Five existing profiles on the 62 saved sources gave 310 unchanged new/old relevance-metadata
  comparisons. All 35 local execution-guard/preparation tests passed, without live calls.
  The additional one-shot preparation/replay is offline, not a replacement for real reader,
  verifier or native App acceptance. No further model/search calls, credential reads, delivery,
  stage, commit or push are included in this repair.

- **Topic knowledge source closeout (2026-10-29, unreleased):** explicit organization of saved
  public deep reads, native multi-label classification, typed semantic relations and exact cited
  claim navigation are implemented. Source-only ledger entries are not given invented features.
  Saved browsing is local; explicit organization uses the configured reader model and cost
  confirmation, without discovery, PDF rereading or delivery. Failed/cancelled organization retains
  committed knowledge. Two real organizations on the same paper pair give partial quality evidence,
  not an autonomous-knowledge accuracy guarantee. Automatic/incremental organization, user-edited
  facets, periodic consolidation and broader-topic quality remain unimplemented or unaccepted.
  The App currently submits all reports for the selected topic, without a date/report picker;
  serialized input above 512,000 characters is rejected before a model call, not truncated.
  Physical keyboard/focus, help dismissal, VoiceOver, multiple displays and larger-graph/resource
  acceptance remain open. Existing beta downloads are unchanged. The dated checkpoints below retain
  their original scope; an early "not implemented" or "no live calls" statement is historical, not
  the final cumulative status. [Current user guide](macos-app.md#unreleased-candidate-organize-saved-papers).

- **Codex default model update (2026-10-28, unreleased):** source App/CLI defaults and newly
  generated scheduler snapshots use `gpt-6-luna/xhigh`. Updated App startup migrates the former
  built-in Luna verifier model while preserving the selected effort, custom models and DeepSeek
  selection. The existing Terra/high migration still applies. Installed Apps, existing scheduler
  snapshots, reports, caches and past live acceptance records are unchanged. No live validation
  of the new model or package rebuild is included in this update.

- **Popover startup fix (2026-10-27, unreleased):** the earlier missing-window check
  had two separate causes. The old layer-zero observer cannot recognize the native layer-25
  popover. Independently, the production App requested its first presentation while AppKit's
  status-item window was still zero-height or offscreen; it did not reopen after positioning.
  The minimal App-only fix waits for that window's move/resize/screen notifications, then releases
  those observers when the anchor is ready or presentation is cancelled. There is no timer,
  polling, new engine behavior or change to report content. Regression tests cover zero-height
  and offscreen anchors plus close/toggle cancellation. Full offline Python and Swift regression
  passed: 329 Swift tests in 59 suites, with the same two optional frozen-engine tests skipped.
  A disposable native-only App using the production entry point, paused isolated fixture data
  and no engine/helper observed an on-screen popover before any status-button action; subsequent
  AX status-button actions could open it again. This is controlled automation, not physical input
  or sustained reading acceptance. It exited normally, with no jobs/descendants and unchanged
  isolated files and retained candidate. The retained candidate was not rebuilt, no installed App
  or DMG was replaced, and manual reading/VoiceOver/multi-display checks remain deferred.
  [Cause and verification bounds](superpowers/plans/2026-10-26-native-reading-polish.md#offline-popover-startup-diagnosis-2026-10-27).

  A subsequently authorized independent packaged candidate reused the existing local signing
  identity and unchanged frozen engine. Release-mode build, static bundle verification and
  deep/strict signature checks passed; its designated requirement matches the retained candidate.
  With fresh paused isolated fixture data, the real signed candidate automatically showed its
  layer-25 popover before input, completed two AX status-button hide/reopen cycles, and exited
  through its own native Quit menu. Owned-window capture confirmed the isolated home screen.
  No jobs or descendants remained, and all isolated data plus retained/normal App file hashes
  were unchanged. This is packaged startup acceptance, not physical reading, extended resource
  measurement or a Release/DMG update. The user subsequently authorized reviewed signed-off
  source closeout to the existing Draft PR; manual reading checks remain pending, and merge
  or Release updates are not authorized.

- **Native reading content/figure repair (2026-10-27, unreleased):** the App now retains the
  previously omitted public legacy details and figure explanations. Distinct original captions
  remain available without replacing their translations. The figure heading and chapter menu
  share the actually loaded thumbnails, so missing, unsafe or undecodable images cannot leave an
  empty chapter or floating notes. Loading remains limited to the visible paper; hide/switch and
  cancellation checks cover releasing images and ignoring cancelled stale work. Full Python and
  Swift regression passed (327 Swift tests in 59 suites; two existing optional frozen-engine
  tests skipped), along with Ruff, localization, privacy and diff checks. Physical reading-click
  confirmation remains deferred. Research, generated reports, channel renderers, true configuration
  and retained App/DMG packages are unchanged.
  [Scope and verification](superpowers/plans/2026-10-26-native-reading-polish.md#follow-up-public-content-and-available-figure-chapters-2026-10-27).

  A subsequent independent candidate build reused the existing local signing selection and frozen
  engine. Bundle/signature checks passed and retained App file trees stayed unchanged. Controlled
  native checks of the current production views covered Chinese/light and English/dark fixture
  reports: supplementary prose and valid figure explanations are visible; all-unavailable figures
  leave no body heading or chapter menu action. Fixture files stayed unchanged with zero secret
  value reads or new jobs. The candidate process separately started and quit with isolated paused
  configuration, an empty queue and no child processes. Its popover visibility was **not accepted**
  by the automated startup checks; actual status-item input remains pending. This is not complete
  packaged-reader acceptance, a new DMG or a published update.
  The authorized source closeout keeps the fixes/tests and acceptance documents in separate
  signed-off commits on the existing PR branch. Local App/DMG files, screenshots, fixture data and
  raw acceptance logs are excluded. The PR remains Draft; merge and release are not authorized.

- **Native reading closeout for Draft review (2026-10-26):** the accumulated overview, public
  paper browsing, evidence and pane/typography changes were independently reviewed as one set of
  34 files, with no verified production defect. The user explicitly deferred the remaining physical
  reading-click confirmation; it is not passed and is not a Ready/release gate claimed by this work.
  Chinese/light and English/dark new-topic sheets have bounded native open/cancel acceptance,
  with unchanged fixture topic/job counts and no credential-value reads. Source commits and a
  Draft PR are the authorized closeout; no beta package or release changes are included.
  [Acceptance scope and remaining checks](superpowers/plans/2026-10-26-native-reading-polish.md#authorized-closeout).

- **Native pane/typography follow-up (2026-10-26, unreleased):** grouped settings and diagnostics
  now fill the shared adaptive detail surface instead of adding an outer inset rectangle. Native
  grouping and navigation materials remain. Topic/report toolbar insets are aligned; paper reading
  uses system proportional 15-point body text, clearer section spacing and primary-color card
  questions, with no added font asset or dependency. The English HTML entry now says Full daily
  report. A bilingual hosted regression reproduced the 20-point form inset and passed after the fix;
  long native reading at narrow widths also passed. Full Python/Swift regression passed, with the
  existing opt-in frozen-engine checks still skipped, followed by nine focused UI tests after the
  last text-style adjustment. Bundle, signing and fresh read-only review passed. Isolated native
  captures cover English/dark and Chinese/light pages; scroll, return, Escape and compact/full
  restoration passed without new jobs or credential reads. Extended repeated-menu automation hit
  a tracking/focus limit and is not claimed complete. Reports and prior Apps remain unchanged;
  physical input, onboarding/sheets, VoiceOver and multiple displays remain separate manual checks.
  [Details and bounds](superpowers/plans/2026-10-26-native-reading-polish.md#follow-up-consistent-content-panes-and-reading-typography).

- **Native reading polish candidate (2026-10-26, unreleased):** fixed reading navigation now adds
  report-scoped paper switching and jumps to existing sections, including repeat selection of the
  same chapter. Evidence keeps verbatim quotes with leading alignment, distinct locations and
  tinted safe source links. Friendly topic headings are shared across home, history and report
  overview; original report titles remain available in report information and delivery confirmations.
  Preview cards prioritize existing research questions, then core ideas, then summaries; claim counts
  are secondary and explicitly not independent replication or quality rankings. Delivery is shown
  only in report overview, with report-level fold state retained while reading. Full Python regression,
  317 Swift tests in 57 suites, Ruff, privacy, bundle/signature and a fresh read-only review passed.
  Controlled native input verified repeated jumps, paper switching to the top, return, Escape/reopen,
  compact/full restoration, retained delivery folding, native picker arrow/Return selection and both
  channel confirmation cancellations. Fresh system-window captures cover cards, reading and evidence
  in both languages and appearances; full HTML opens and returns without a persistent delivery block.
  Original and isolated report artifacts are
  byte unchanged; no new jobs or credential-value reads occurred. Physical keyboard, VoiceOver,
  multi-display and external-click acceptance are not implied by these local-input checks.
  The separately signed candidate preserves both prior Apps and real configuration; no published
  package has been replaced. [Scope and verification](superpowers/plans/2026-10-26-native-reading-polish.md).

- **Native paper browsing candidate (2026-10-26, unreleased):** opening a report now starts with
  previews of its existing public deep reads, then a selectable native paper detail with sectioned
  explanations, claims and original evidence. Additional discovered sources are listed separately,
  not presented as verified papers. The dated report list and explicit full-HTML report remain.
  Previews and native detail do not preload WebKit. Safe local raster images are decoded on demand;
  legacy PDF page screenshots and unsafe/missing images remain excluded. Existing report files,
  research/evidence behavior, channel confirmations and published packages are unchanged.
  Python regression, Swift regression (313 tests in 55 suites), focused data/image checks, privacy,
  bundle/signature and read-only review passed. Isolated native input exercised both papers,
  scrolling, return, Escape/reopen and full HTML
  in both languages and appearances, with no new jobs or credential-value reads; all original/copied
  artifacts were byte unchanged. Physical status-item routing and figure-load hide/remount stress
  remain distinct from this bounded acceptance. Cross-day paper accumulation, relation graphs,
  incremental research judgments and per-paper live progress are still future work.
  [Scope, layers and acceptance](superpowers/plans/2026-10-26-native-paper-reading.md).

- **Home hierarchy candidate (2026-10-26, unreleased):** secondary report titles, a clearer native
  reading action and less completed-task repetition improve the full and compact homes without
  changing their dimensions. Active/failure/empty/configuration attention stays visible; channel
  attention remains with the report. Existing same-day read and confirmed regeneration behavior
  is preserved without showing a second equivalent Run Now entry. Full Swift regression passed
  (301 tests in 52 suites); fresh bilingual light/dark and edge-state native captures were checked.
  Both new reader actions opened the existing report and returned without new jobs or secret reads.
  This is presentation polish, not completed paper cards, short research briefs or evidence views.
  [Scope and acceptance](superpowers/plans/2026-10-25-native-visual-alignment.md#home-hierarchy-follow-up-2026-10-26).

- **Reader return/scroll follow-up (2026-10-26, unreleased):** reproduced the expanded Delivery
  disclosure inflating native split-view minimum height and pushing navigation outside the window.
  A presentation-only minimum content width fixes that measurement without changing window size,
  HTML, the research pipeline or sending policy. Regression now exercises actual direct/retained
  workspaces in both languages, smaller content bounds and bidirectional scrolling; full Swift
  regression passed with 299 tests in 52 suites. Isolated native clicks verified expand, return,
  reopen, both confirmation cancellations, Escape and compact/full restoration with no new jobs
  or credential-value reads. Four system-window captures cover bilingual light/dark readers.
  Controlled local outside-click routing passed; physical cross-application mouse/trackpad checks
  remain manual. Old App, real configuration and published beta are unchanged.
  [Cause, scope and evidence](superpowers/plans/2026-10-25-native-visual-alignment.md#reader-follow-up-2026-10-26).

- **Unreleased native visual-alignment candidate (2026-10-25):** home typography and adaptive
  reading backgrounds are implemented; the reader now groups existing WeChat/email controls in
  one Delivery disclosure with independent summary states and one-time attention expansion.
  Full Swift regression (297 tests), Python regression, Ruff, privacy, bundle/signature checks
  and a local read-only review passed. Original report artifacts and isolated copies are byte
  unchanged. Own-view snapshots cover bilingual light/dark layouts, not system glass rendering.
  System capture and popover focus initially blocked native click/cancel/Escape acceptance; the
  reader follow-up above records what subsequently passed without substituting state tests. Old App and published beta remain
  unchanged. [Scope and acceptance](superpowers/plans/2026-10-25-native-visual-alignment.md).

- **Unreleased native overview candidate (2026-10-25):** the first product-prototype slice adapts
  the homepage and four coarse phases to existing App state. It separates current attempts,
  retained effective reports and channel attention without changing the research pipeline or
  renderers. [Scope and layer boundaries](superpowers/plans/2026-10-25-native-research-overview.md).
  Offline Python and Swift regression, privacy, bundle and signing checks passed. Native fixture
  captures cover 32 bilingual light/dark home states and 24 outcome states. They verify layout,
  not live research. Automated button navigation stopped at an unrecognized expand control;
  fresh manual interaction and visual acceptance remain pending. This is not part of the
  published beta. Paper cards,
  per-paper progress, automatic question briefs and a persistent relationship graph remain future
  work, not hidden functionality behind the new layout.

- **v0.3.0b1 Pre-release published (2026-10-25):** source metadata is aligned at `0.3.0b1` for CLI and
  bundled engine, with App short version `0.3.0`, build `2`, and the same full beta identifier.
  PR #1 was merged using Rebase and merge; tag `v0.3.0b1` points to merged `main` commit `e1eca67`.
  The [Release](https://github.com/SleepyLGod/research-radar/releases/tag/v0.3.0b1) provides the final
  DMG and checksum; CLI installation uses the source tag, not a standalone executable or PyPI package.
  Earlier versions remain unchanged. [Release notes](releases/v0.3.0b1.md) describe the packages,
  completed checks, and known limits. Publication is not notarization or complete first-use acceptance.

- Paper-first source selection for research briefs.
- Topic concept gates for precision-sensitive discovery.
- Outcome-based source history so daily reports suppress a paper only after a successful report
  outcome. A failed reader, verifier, or artifact write can be retried as new; version updates and
  paper-family aliases remain visible.
- Source-history outcome memory so later runs can show when a source previously appeared in a
  daily report or WeChat draft. History write failures warn without invalidating an otherwise
  successful research run.
- Unique attempt IDs and owner-only run/history directories, so same-day reruns never overwrite
  one another and the report date remains a separate manifest field.
- Multi-topic eval gate v1 across `agent-memory`, `llm-reasoning-eval`, `rag-systems`, and
  `llm-inference`, validated with a real four-topic WeChat draft smoke.
- Topic bootstrap quality lint for editable YAML drafts, with topic-specific signals for inference
  serving, robot foundation models, and long-context evaluation.
- Source-aware paper acquisition for arXiv and OpenReview, including OpenReview PDF ingestion.
- Full-paper reading packets from extracted PDFs, with a completeness gate that rejects
  abstract-only HTML for research briefs.
- Atomic claim units, claim linting, anchor completeness checks, and quote-only anchor repair.
- Conservative public explanations (unreleased source): reader paragraphs and supporting claim IDs
  remain available for review, including localization with IDs preserved. `ArticleDraft` public
  explanation sections use only existing verified atomic-claim text, not unverified reader prose.
- Table-aware evidence windows for experiment and result claims.
- Tavily web search adapter, web-result canonicalization, and web search diagnostics.
- Source centrality reranking and curated public daily source lists.
- DeepSeek `deepseek-flash` with explicit thinking and `high` reasoning effort as the default reader route.
- Codex `gpt-6-luna` with `xhigh` reasoning effort as the default verifier route; other
  command-backed providers remain optional.
- Opt-in model call cache and runtime summaries for reader/verifier cost audit.
- Publishable-only verifier review and conservative anchor-repair skipping to reduce wasted first-run
  model work.
- Failed-run diagnostics for provider and transport failures.
- OpenAI-compatible model requests retry a typed connection interruption once after one second,
  within the remaining request budget. HTTP/configuration/response-format errors are not retried;
  cancellation interrupts retry waiting. Publishers and whole research runs are not auto-retried.
- WeChat draft-only creation for manual review in the WeChat editor, validated with real drafts;
  no auto-publish or mass-send.
- Long-form daily article rendering with a top contents list, deep-read paper sections, other-source
  links, seen-before fallback, and concise evidence notes.
- Public writing style contract for reader explanations and localization, plus non-blocking style
  warnings for template-like public text.
- Paper figure support from arXiv source assets and conservative PDF-only figure crops. PDF point
  coordinates are converted once at render time, and crops containing text, another caption, or
  clipped edges fail closed; full-page PDF screenshots are not allowed as public figures.
- Verified mechanism diagrams and improved figure selection for daily public articles.
- Local Public Archive/RSS export from `ArticleDraft`, including static daily report pages, a
  research-journal index, public metadata, and a feed. A Chinese GitHub Pages deployment is live;
  the Git checkout publisher adds preflight, signed-off commit, and push automation without tying
  the exporter to GitHub. `/papers/` remains a future single-paper knowledge base.
- Private SMTP email v1 can render HTML/plain-text from `ArticleDraft`, embed safe PNG/JPEG figures
  with CID, and send one report to one personal inbox. Gmail TLS/App Password self-send has been
  validated end to end. It does not manage public subscribers.
- Local launchd scheduler generation and lifecycle commands for daily WeChat draft jobs, including
  install, status, run-now, uninstall, overlap protection, validated run handoff, process-group
  watchdogs, live bounded logs, and redacted last-run state.
- Zhihu-specific Markdown export v2 from `ArticleDraft`, including a title-free two-level document,
  flat source lists, safe local assets or public image URLs, and schema-v2 export metadata. The
  export has been validated in the real Zhihu editor; login and automatic publishing remain out of
  scope.
- Privacy scan, redaction, local secret handling, and no auto-publish boundary.

## Earlier Model-Evaluation Roadmap (2026-10-29)

### Next: Reader Choice And Real Research Quality (2026-10-29)

The user prioritizes useful research output and model choice before another workspace control.
This is a proposed execution sequence, not authorization to consume credentials, run models,
change saved routes, send reports or commit/push this documentation update.

1. **Validate GPT as reader.** The CLI already routes deep reading independently through an
   existing provider, including Codex; the native App currently offers verifier selection, not a
   reader picker. First evaluate the requested `gpt-6-luna` through the existing Codex provider
   against the current DeepSeek reader on identical saved paper inputs. Keep the reading schema,
   prompts and evidence gate unchanged. Confirm the actual model/effort and cache identity;
   transport support does not establish long-paper reliability. Prefer a separately chosen
   verifier for the initial trial, and do not treat agreement or a high pass count as independent
   truth. A native reader picker follows the shared-route validation, not a second reading stack.

2. **Produce broader real material for human acceptance.** Use two separate topics: agent memory,
   and semantic query processing, with the latter's scope reviewed explicitly (for example LLM
   semantic operators/query optimization, rather than silently substituting text-to-SQL or generic
   RAG). A proposed first batch is one Chinese report per topic, each with a deep-read cap of four;
   a separately approved second batch can add one report per topic to inspect accumulation.
   These are attempt/budget caps, not promises of four publishable papers. Preserve actual dates,
   paper identity, versions and source history; do not fabricate cross-day records or reread old
   papers just to fill the count. Approve route, call/retry bounds and quota/cost budget before
   running. Keep real settings unchanged in an isolated workspace and disable both delivery
   channels. After reports exist, explicitly organize the accumulated public reads per topic and
   present reports, categories, relations and both-side evidence for user review. This is full
   reorganization, not implemented incremental memory. Check input capacity before model calls;
   fail visibly rather than truncate or claim complete coverage. Judge relevance, faithful methods,
   experimental qualifications, category usefulness and relation support, not claim/node counts.

3. **Evaluate NVIDIA-hosted candidate models before automatic routing.** Official
   [catalog](https://build.nvidia.com/models), [LLM API reference](https://docs.api.nvidia.com/nim/reference/llm-apis)
   and [Developer Program FAQ](https://docs.api.nvidia.com/nim/docs/product) were checked on
   2026-10-29. Free prototyping access is not a promise that every model is free, unlimited or
   production-stable; account eligibility, rate limits, terms and model availability still require
   verification. Reuse the OpenAI-compatible provider for compatible hosted endpoints, with
   model-specific parameter/structured-output/long-input checks. Do not install weights, Docker
   or a local NIM server. Keep model-catalog refresh distinct from inference probes and quality
   evaluation. Start with an explicit refresh and a small candidate allowlist; later automation
   needs an approved cadence and evaluation budget, not continuous idle polling or a model sweep.
   Reader and verifier need separate task-specific results on fixed paper/evidence fixtures,
   recording grounding, false acceptance/rejection, completeness, latency and known costs/limits.
   Newest, fastest, largest, or HTTP-successful does not mean best. Promote a recommended route
   only after evaluation and user confirmation; pin the chosen model for each run, preserve audit/
   cache identity and never silently change providers halfway through a research attempt.

4. **Deferred: organization report/date selection.** Keep the earlier scope/capacity suggestion
   as a future App task. The existing complete-report-list service contract can be reused; no
   picker, incremental merge or batching is implemented by this roadmap update. Automatic/
   incremental organization, user-confirmed facets and periodic consolidation remain separate.
