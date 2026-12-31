# ResearchRadar roadmap

The goal is to help a reader decide what a paper establishes and check the evidence.
Delivery is optional. [Previous acceptance records](acceptance-history.md#workspace-and-beta-checkpoints)
describe their own revisions, not today's backlog.

## Current State

### Unreleased · Reading and evidence

- [Tables and citations](macos-app.md#check-a-citation): show a repeated table
  once per section, keep the paragraph citations and focus the requested claim
  when following a reference from the synthesis or graph.
- [History](macos-app.md#papers-across-reports): group repeated listings without
  hiding readings or links to the original reports.
- [Original figures](reader-input-evidence.md#tables-and-original-figures): share
  extraction across daily and individual readings. Retain the preview when a
  higher-resolution rendering cannot be verified.
- Offline replay across 21 reports: 17 table appearances became 16, with all
  669 reference targets retained. History grouped 144 occurrences into 57 rows,
  including 26 separate readings. All 30 saved figures opened. This checks
  existing images, not extraction coverage for unseen PDFs.
- Still to check: physical trackpad gestures and the external publication fixture.
  No changes to the published download.

### [v1.0.6 · build 15](releases/v1.0.6.md) · [Published release](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.6) · [PR #23](https://github.com/SleepyLGod/research-radar/pull/23)

- [Topic synthesis](macos-app.md#organize-saved-papers): omit an otherwise valid
  judgment with an empty citation list only if another cited judgment survives.
  Keep focused studies and saved snapshots strict.
- [Structured review](reader-input-evidence.md#reusing-verified-facts): use short
  target IDs within each request. Preserve evidence bindings, raw responses
  and compatibility with earlier receipts.
- [Library](macos-app.md#papers-across-reports): group confirmed mirrors and
  editions for display. Search all titles, open the most recent available
  reading and retain each version's report. Grouping does not affect daily
  selection, retry eligibility or read status.
- [Reading](macos-app.md#organize-saved-papers): show one graph node per work.
  Keep comparisons between editions in the node details. Distinguish matching
  titles by version or source and open evidence in the cited reading.
- Offline replay: inserting one uncited judgment left all nine cited judgments
  and 18 relations intact across 20 papers. Six saved review batches replayed
  with the same 736 decisions. These checks establish attribution and replay
  behavior, not the accuracy of the model's reasoning.
- Offline replay: 22 versions displayed as 21 works. All 19 relations remained
  available (18 between works, one version comparison). All 3,269 references
  resolved to the original report, version, claim and evidence. Without the
  supporting reading inputs, the snapshot still displayed 22 separate works.
  Checked both editions' evidence jumps and return navigation in the App.
- **Build 15:** 2,944 Python tests and 464 Swift tests passed, including
  the separately enabled cases. The isolated native App ran a scheduled brief
  with the offline test engine and preserved its report index across restart.
  The read-only DMG matched staging. Production preflight and both tokenizers
  passed. Local signatures match v1.0.5. Gatekeeper rejected the unnotarized App.
  See [verification limits](releases/v1.0.6.md#verification-limits).
- The public DMG and SHA256SUMS matched the staged files byte for byte.
  The downloaded App passed signature checks and offline preflight; Gatekeeper rejected it.

### [v1.0.5 · build 14](releases/v1.0.5.md) · [Published release](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.5) · [PR #22](https://github.com/SleepyLGod/research-radar/pull/22)

- [Daily reports](macos-app.md#papers-across-reports): check paper titles for
  resource-list wording without treating a query example in the abstract as
  a list. Chinese reports now label previously seen sources as historical,
  not necessarily read. No change to stored history, retries or version selection.
- [Evidence](reader-input-evidence.md#targeted-reader-and-verifier-instructions):
  send equivalent written percentages for semantic review. Allow independently
  verified caption facts to reach paragraph review without admitting an
  unresolved table comparison.
- **Replay:** two saved sets of 42 candidates each. Farsight went from
  excluded to second in the first eligible ranking; the second set's roles
  were unchanged. In the earlier live check, the Verifier confirmed the Join
  result, but the Writer did not include it in the prose. The multimodal
  timing caveat survived final review. All 37 approved paragraphs matched
  on offline replay. The separate appendix gap remains unresolved.
- [Discovery](usage.md#daily-research-run): share bounded rate-limit handling
  across OpenAlex and Semantic Scholar. Recognize a complete topic phrase in
  both a query and a paper. Check web links for full PDFs only after ranked
  papers leave slots open. Skip unnecessary gists. On 44 saved candidates,
  two known PDFs matched prior readings; the first web candidate qualified
  for a PDF check, not an automatic reading.
- [Tables](reader-input-evidence.md#targeted-reader-and-verifier-instructions):
  bind multi-line headers and table boundaries to printed evidence. Retain
  independently verified measurements without displaying incomplete comparisons.
- [Knowledge](reader-input-evidence.md#reusing-verified-facts):
  `topic-knowledge:17` sends verified facts, not a second copy of their source
  excerpts. Existing snapshots remain readable. Offline reconstruction matched
  the saved fingerprint: 18 papers, 2,664 facts and 4,786 evidence links.
  The 86 facts without matching receipts stayed out. Links for eight judgments
  and 15 relations resolved; this is not independent semantic verification.
- [Reading](macos-app.md#organize-saved-papers): separate analysis from grouped
  evidence, expand excerpts on demand and return from reports without losing
  position. Scope partial-report gaps to each paper and count filtered results.
- **Build 14:** 2,920 Python tests and 40 targeted Swift tests passed, including
  the offline frozen workflow and a historical Chinese report. The earlier
  full Swift run covered 458 tests across 77 suites. The read-only DMG matched
  staging. The production engine passed offline preflight and tokenizer checks.
  Local signatures match v1.0.4. Gatekeeper rejected the unnotarized App.
  The downloaded DMG matched the published SHA-256 and passed signature checks. See [verification limits](releases/v1.0.5.md#verification-limits).

### [v1.0.4 · build 13](releases/v1.0.4.md) · [Published release](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.4)

- **Input:** `topic-knowledge:16` maps each short fact ID to its text and excerpt
  IDs instead of repeating field names for every fact. Topic synthesis and
  focused studies still send the full selected evidence in one request. Saved
  snapshots, citation checks and model defaults are unchanged.
- **[Codex CLI](providers.md):** distinguish a reported character limit from a
  model context rejection. Neither error triggers an automatic retry. The
  previous snapshot remains available. No file-based reading or automatic
  summarization was added.
- **Offline replay:** on the same 12 papers, the prompt fell from 1,053,013 to
  997,687 characters. All 1,846 facts, 808 distinct passages and 3,318 links
  matched. Both saved responses (735 and 955 citations) resolved to their original
  references. This checks attribution, not whether the conclusions follow.
  A larger collection can still exceed the CLI limit.
- **Build 13:** 2,848 Python tests plus three opt-in frozen-engine tests and
  37 targeted Swift tests passed. The mounted DMG matched staging. The signed
  production engine passed offline preflight and both tokenizer checks. An
  isolated App copy with a test engine ran one scheduled brief and preserved
  its index across restart without repeating simulated delivery.
- **Distribution:** same local signing certificate as v1.0.3, no Apple
  notarization. Local Gatekeeper assessment rejected the mounted App. See
  [verification limits](releases/v1.0.4.md#verification-limits). The public DMG
  and SHA256SUMS matched the local files byte for byte after download.

### [v1.0.3 · build 12](releases/v1.0.3.md) · [Published release](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.3)

[PR #20](https://github.com/SleepyLGod/research-radar/pull/20) merged into main.
The DMG and SHA256SUMS downloaded from the public release matched the local files byte for byte.

- [Discovery](usage.md#daily-research-run): distinguish empty results from failed
  queries. Stop repeated Semantic Scholar requests on rate limits and retain
  OpenAlex failure counts. Partial daily runs keep a redacted discovery summary
  and local candidate and selection records without publishing a history update.
- [Selection](macos-app.md#3-read-the-report): use topic relevance and actual
  ranking rather than a second score cutoff. Distinguish a listing, a failed
  attempt and a successful read. Prefer the newest eligible numbered revision.
  New daily reports and partial previews save the PDF fingerprint with each
  retained reading, independent of the filename. A matching PDF does not
  consume another reading slot or appear as a new source.
- [Evidence](reader-input-evidence.md#targeted-reader-and-verifier-instructions):
  send glued percentages and multipliers for semantic review. Keep independently
  supported methods and limitations without restoring incomplete comparisons.
- Offline replay: both the 43- and 45-candidate sets skipped identical SemMV and
  Sema PDFs. The 43-candidate set selected DecideSQL and LOTUS v3. In the other
  set v3 displaced v2 but ranked outside the two available slots. Using the
  original review decisions, DecideSQL retained 23 instead of 20 paragraphs;
  LOTUS retained 33. Two LOTUS numbers became reviewable, not approved.
- Offline checks: 2,849 Python tests, the 456-test Swift suite and five separately
  enabled frozen-engine checks passed, along with Ruff, privacy scanning and local
  bundle verification. An isolated App copy with a test engine produced one
  scheduled brief. Restart preserved the index and did not repeat delivery.
  No live research or delivery was used for this final regression.
- Build 12: the read-only DMG matched staging. App, engine and PDF helper
  signatures verified against the v1.0.2 local signing identity. **Gatekeeper
  rejected the mounted App**; no Apple notarization or browser-download launch
  test. See [verification limits](releases/v1.0.3.md#verification-limits).

### [v1.0.2 · build 11](releases/v1.0.2.md) · [Published release](https://github.com/SleepyLGod/research-radar/releases/tag/v1.0.2)

- **A · [Reading and evidence](reader-input-evidence.md#targeted-reader-and-verifier-instructions):**
  recover numeric spacing on PDF pages with embedded figures without changing the
  source text. Discard the spacing marker of a removed duplicate run so it cannot
  split the next identifier. Keep independent findings separate from disputed interpretations.
  A located value still needs evidence for its meaning and experimental conditions.
- **B · [Daily paper selection](macos-app.md):** keep distinct papers with the same
  title separate when identifiers in the same catalogue disagree. A mirror
  inferred by title cannot carry reading success across a title change.
  Failed downloads remain retryable even when a namesake was read successfully.
  New revisions remain eligible. Existing history is not rewritten. Unicode separators inside JSONL
  strings no longer split records; malformed JSON still fails.
- **Evidence check:** a Stretto rewrite using the same verified facts restored
  both main findings and retained all 12 experiment paragraphs. One limitations
  paragraph still needed review, and three earlier experiment gaps remained.
  The report stayed partial. This is a single comparison, not a general quality claim.
- **Offline checks:** 2,820 Python tests and the 456-test Swift suite passed,
  including frozen-engine workflows with simulated services and the two opt-in
  Swift checks for a saved Chinese report and configuration export.
  Replaying both original PDFs on merged main before the version bump preserved
  the extracted text. Stretto's numeric spacing markers changed from 14 to 32;
  the compilation paper retained one. No model was called in this replay.
- **Build 11:** DMG integrity, mounted App comparison, local signatures, license,
  production engine preflight and both tokenizers passed. A separate copy with
  simulated services produced one scheduled report and kept the same index on
  restart. Gatekeeper rejected the locally signed, unnotarized App. See the
  [remaining checks](releases/v1.0.2.md#verification-limits).
- **Published package:** the draft and public downloads of the DMG and
  `SHA256SUMS` matched the local files byte for byte. The public DMG passed
  integrity checks. The mounted App matched staging and all three signatures
  verified against the v1.0.1 certificate. Gatekeeper again rejected the App.

### [v1.0.1 · build 10](releases/v1.0.1.md) · [Proxy downloads and knowledge validation](https://github.com/SleepyLGod/research-radar/pull/17)

- **Downloads:** daily and manual reads respect HTTP proxies and bypass rules
  on each redirect. Direct connections pin checked public addresses. A proxy
  resolves the destination itself; failures never trigger a direct retry.
  Host checks use the same IDNA spelling as the request. HTTPS tunnels keep
  IPv6 brackets in the Host header.
- **Knowledge:** resolve request-local reference IDs at their schema locations.
  Field errors identify the path and reason without quoting model data.
  A rejected update leaves the current snapshot intact. The original failure
  did not identify the field, so its exact cause remains unknown.
- **Evidence:** one v15 rerun on the same eight papers and 1,348 facts completed
  in 369 seconds (7 judgments, 10 relations, 6 questions). This was a rewrite,
  not new evidence. Four saved snapshots replayed with 2,019 references intact.
- **Release checks:** 2,804 Python and 456 Swift tests passed. The downloaded
  DMG and checksum file matched the local release byte for byte. Nested
  signatures, the license, offline preflight and both tokenizers passed.
  Gatekeeper rejected the locally signed, unnotarized App. Browser first launch
  and testing with the VPN physically disconnected remain unverified.

### [v1.0.0 · build 9](releases/v1.0.0.md) · [C1 and D](https://github.com/SleepyLGod/research-radar/pull/16)

The locally signed App passed strict signature checks but the local Gatekeeper
assessment rejected it. Apple notarization remains deferred. See the release
notes for the verification limits.

- **C1 · Upgrades:** both build modes keep the existing App ID and
  `ResearchRadar-Dev` folder. Only development builds honor
  `RESEARCH_RADAR_DEV_ROOT`. The default providers no longer include a personal
  CLI wrapper. Explicitly configured Claude CLI commands still work.
- **D · Desktop:** quitting from the status menu, Cmd+Q or a system quit request
  now uses the same shutdown path. The App waits for cancellation before exiting.
  Text fields use standard macOS edit commands.

**Isolated Mac checks:** upgrading a v0.9.0 copy preserved five report IDs and
all 47 checked files. Six papers had deep readings; the saved synthesis still
covered five and showed one new paper. A citation opened SemMV page 4 and
returned to the expanded reference. Window resizing, moving between displays,
compact mode and Cmd+A were exercised through automation. Quitting a running
offline job now records cancellation instead of interruption after restart.

**Offline checks:** 2,781 Python and 456 Swift tests passed, including the
opt-in checks. Ruff, privacy scan, local signature verification and isolated
restart passed. The daily App was updated in place. No live research or delivery.

### v1.0.0 · [A and B](https://github.com/SleepyLGod/research-radar/pull/15)

- **A · Downloads and delivery:** public material downloads check each redirect
  and connection address, reject incomplete responses and limit size to 64 MiB.
  Only a missing key permits key creation. Ordinary publication rejects local
  papers, partial reports and non-ready outcomes. The confirmed partial-email
  path stays separate; legacy drafts without an outcome remain readable.
- **B · Paper identity:** discovery, history, PDF and figure selection share
  revision handling. A matching identifier can refine an unversioned arXiv link
  but cannot override an explicit revision. OpenReview IDs are case-sensitive.
- **B · Recovery:** an absent workspace reads as empty. Load the ledger before
  calculating coverage or confirming a study to exclude unavailable reports.
  Once confirmed, the report set stays strict. After a cleanup timeout the App
  checks that the old process group exited before admitting another job.
  Missing readable text now has its own bilingual error.

**Offline checks:** 2,781 Python and 456 Swift tests passed, including seven
opt-in Swift checks. The frozen engine ran with simulated services. The locally
signed daily App was updated and launched. No live research or delivery was run.

### v1.0.0 · [Daily reading history and topic synthesis](https://github.com/SleepyLGod/research-radar/pull/14)

- **Daily selection:** the App now uses the topic ledger to skip versions with
  a saved deep reading, even from a partial report. A listing alone does not
  count as read. New versions stay eligible. Publication history is unchanged.
- **Live check:** the first brief repeated JEVDB and Larch. With the fix, a
  separate run added Meta Engine and UniBays to the six-paper collection.
  The first eight-paper update failed validation. Model responses may now omit
  a null `missing_reason` for a known feature. Saved snapshots and references
  still require strict validation. Field errors identify the location without
  exposing unexpected keys or values.
- **Topic synthesis:** keep `topic-knowledge:15`. Versions 13, 14 and 15 each
  ran once on the same 1,348 facts and 554 passages. The v15 result paired
  pruning with match retention, but the visible conclusions were not shorter
  and the break-even estimate remained in the citations. These runs compare
  writing, not new evidence or independently verified conclusions.

**Offline checks:** 2,765 Python tests passed. The 454-test Swift suite passed
with conditional checks, plus five opt-in frozen-engine checks. An isolated
App with simulated services preserved the report index across a restart.

### v1.0.0 · [P0 / P1](https://github.com/SleepyLGod/research-radar/pull/13)

- **Codex:** use a temporary working directory and count CLI events on failure.
  Default to 30 minutes per call without overriding saved timeouts. Provider failures
  retain input estimates, not response excerpts, and do not trigger format repair.
- **Selection and review:** apply the same topic check to research-brief papers
  before deep reading and in the source list. Distinguish numeric lists from grouped
  digits. A recovered PDF word boundary only permits semantic review. A cited comparison
  can bring its missing verified setup to review, not unrelated outcomes.
- **Topic synthesis:** `topic-knowledge:13` groups excerpts by paper and omits a URL
  only when it is the paper's sole matching source. Offline replay preserved all 746
  facts, 409 passages and 1,399 evidence links across six papers.

**Targeted live follow-up:** after three timeouts, separate calls on saved inputs
completed LOTUS reading (465 s), Sema final review (64 s, 32/32 paragraphs including
the main finding) and six-paper synthesis (254 s). All finished inside the old
15-minute limit. This does not identify the original cause or validate a new daily run.

### [v0.9.0 · build 8](releases/v0.9.0.md) · macOS release

- **A · Writing and evidence:** lead with the main comparison and its limits.
  Distinguish measurements after a dash, signed values and ranges from model IDs.
  Matching digits locate evidence; the verifier still checks meaning and direction.
- **B · Daily sources and synthesis:** complete and partial research briefs now use
  the same source list. Keep selected papers, deduplicate other versions and filter
  weak topic matches. The topic prompt asks how papers complement or challenge
  one another without requiring a second citation for a standalone finding.
- **C · Tables:** replayed six PDFs offline. SemMV Table 4 kept all eight values
  under the correct metrics. JEVDB and Larch still rely on text evidence where
  columns cannot be bound reliably.
- **D · Email:** an eligible partial daily report can be emailed only after explicit
  confirmation in the App. The subject marks it as partial and the opening retains
  the gaps. No automatic delivery, WeChat draft or source-history advance for these
  reports. Single-paper readings remain local.

**Acceptance:** the released v0.8.0 App produced a partial daily report in an isolated
workspace and updated the topic synthesis from three papers to five. A separate v0.9
rewrite using saved facts passed final review for 23/23 JEVDB and 26/26 Larch paragraphs.
Those counts describe the new prose, not coverage of all experiments.

**Freeze checks:** 2,751 Python tests passed with frozen fixtures. The 453-test
Swift suite passed with conditional checks, including the offline workflow and
cover tests. A separate ledger test reopened original evidence with the release
engine. The mounted DMG passed signature, license and tokenizer checks. An isolated
App copy ran a scheduled brief and restarted without duplicating jobs. Model
responses and delivery were simulated.

### [v0.8.0 · build 7](releases/v0.8.0.md) · macOS release

**Offline checks:** 2,729 Python tests passed with the frozen fixtures enabled.
The 452-test Swift suite passed, as did four opt-in frozen workflow and cover tests.
The mounted DMG matched the staged App and included the project license.
An isolated copy with a test engine preserved its report index across restart.

- **Reader:** show the main finding, experiments and limitations before method details.
  Keep methods open when there is no experiment section. A citation into a folded
  method opens it; jumping to an experiment figure does not. In an isolated App,
  a MIRIX synthesis reference opened paragraph 13 and the source on page 6.
- **Writer:** explain why the method works, what changed against the baseline, and
  what the result costs or cannot establish. Keep English terms and precise values.
- **Review:** distinguish required conditions from independent findings. A rejected
  paragraph cannot turn a control added only for review into a requirement for
  other prose. Explicit citations still need support; never show an incomplete table.
- **Saved receipts replayed offline:** public paragraphs / original draft paragraphs:
  MINTEval 29/30, MIRIX 18/18, MemEvolve 15/17, MemGuide 18/19. The disputed MemGuide
  A.I.C. claim remains withheld. These counts do not measure report completeness.

### [v0.7.0](releases/v0.7.0.md) Stage A · reading and delivery

- **A1 · Delivery:** manual App research and retries save reports without queuing delivery.
  Sending an eligible report requires an explicit action. Schedules still use the topic's
  selected channels that are enabled globally. A manual attempt counts for the same day;
  the scheduler does not send that report later. **v0.6.0 still auto-queues enabled channels.**
- **A2 · Navigation:** report history lives under Overview. Library opens the latest deep
  read, keeps version history accessible and searches titles across versions. Going back
  or switching topics respects where reading started.
- **A3 · Reading:** focused studies lead with the answer and limits. Analysis, experiments
  and sources remain available on demand. Explore shows group numbers with the legend.
  The reader shows page numbers without changing evidence identity or stored text.

**Offline checks:** replayed six reports from two topics in an isolated workspace, including
SemMV p. 2 and return to expanded evidence. Separate tests exercised the library return path
and simulated delivery with both channels enabled. No live delivery or new model output.

### v0.7 Stage B · single-paper reports

- **Report quality:** lead with the finding, the comparison that supports it and its
  limits. The Writer can omit unrelated results. The [publication contract](chinese-publication.md#shared-publication-contract)
  still requires the conditions of selected findings and fresh review of the exact prose.
- **Evidence:** section numbers and percentage units no longer block otherwise matching
  evidence. A matching number alone cannot establish the metric, column or attribution.
  Independent findings can survive a rejected sibling; table comparisons and conflicting
  sources must still be checked together.
- **Offline replay:** 324 facts across GroupMemBench, SemMV and MemGuide. All 58 previously
  approved paragraphs (19, 23 and 16 respectively) retained their text and evidence links.
  This preserved prior gaps, including unconfirmed coverage of MemGuide's GPT-4 scoring
  scale. SemMV brought its counterexample forward but grew longer. These are saved runs,
  not a fresh end-to-end evaluation or a claim that all three reports are complete.

### v0.7 Stage C · cross-paper synthesis

- **Cross-paper answers:** state the conclusion and its conditions before the details.
  A comparison is optional. The model cites short, fixed-width IDs from one request.
  The engine restores the original fact IDs before checking paper ownership, duplicate
  citations and relation endpoints. Saved snapshots still use the original IDs.
- **Saved runs, replayed offline:** Agent Memory (143 facts) passed with the earlier
  prompt. In Semantic Query Processing (265 facts), one malformed ID among 114 citations
  invalidated the earlier response. It is still rejected. In one subsequent Astra run
  with short IDs, all 156 citations mapped to 86 facts. The opening shrank from 183 to
  134 characters, but the six judgments with details grew to 1,495 characters from 1,349.
  Agent Memory has not had a live run with short IDs.
- **Remaining check:** distinguish agreement with full recomputation from correctness
  against independent labels, including whether a reused answer was already wrong.
  Reference validation alone cannot verify a synthesis. Neither paper establishes
  how many other rows need recomputing after a single update.

### Released baseline

**2026-12-19 · [v0.6.0](releases/v0.6.0.md).**
The release includes [Explore](#papers-explore) and [focused studies](#v06-focused-research).

**Build 5, offline:** 2,698 Python and 449 Swift tests passed, along with Ruff and
the privacy scan. In the isolated App, a study saved at 16:01 UTC on Dec 18 showed
00:01 on Dec 19 (UTC+8) in the menu and Dec 19 in the synthesis. Opening MemGuide
p. 5 and returning preserved expanded evidence. [Package checks](releases/v0.6.0.md#verification-limits)
are separate from the live runs below.

### v0.5 baseline

Papers opens a saved
research synthesis when available. Judgments and open questions use the snapshot's
own references, independent of graph filters and edges. They are not new verified
paper facts. Older projections without these fields retain classification and ledger access.

- **A1–A3 offline replay:** three separate saved answers (DeepSeek Flash, Sol 6.2, Astra 6.3)
  over the same 170 facts from MemoryArena and Beyond Recall. Native views exposed all
  9 relation explanations, 9 judgments and 10 questions. Of the 19 judgments/questions,
  11 shared no reference with any edge in their own answer. The 42 distinct cited facts
  and 102 excerpts matched the saved reports; only preview report UUIDs were mapped.
- **Native checks:** 720–1200 pt, Chinese and English controls, both appearances, and a
  scripted report evidence round trip with the same scroll offset and expanded sources.
  Still pending: human checks of comprehension, keyboard
  navigation and VoiceOver. Replay checks attribution and display, not model quality.
- **A4:** compared short judgments and detailed analyses from three live v4 runs on
  the same 170 facts. The saved DeepSeek response passed offline after allowing distinct
  reasons for the same relation type between two papers. Identical relations are still
  rejected, and both papers still need supporting references.
- **B1 (offline):** the v5 organization request shares identical excerpts within a paper
  version. The two-paper input fell from 444,886 to 234,638 characters. Three-paper
  Agent Memory and Semantic Query Processing samples fit the former 512,000-character
  limit. All nine sample inputs round-tripped without changing facts or
  citations. This does not measure model accuracy, cost or a general paper-count limit.
- **B2 baseline (resumed):** local token estimates now guide review
  batching without rejecting or truncating input. Resuming from saved facts for EvoMemBench
  and HEAMS produced a local-only partial daily with 215 facts and 43 approved paragraphs.
  Fourteen comparisons and four unscoped evaluation claims remained unresolved.
- **B2 (live App, isolated workspace):** an uninterrupted Agent Memory daily returned
  33 sources and two deep reads (StateMemBench and GroupMemBench). The local report was
  **partial**, not eligible for delivery. Manual organization produced four judgments,
  two relations and three questions. Evidence navigation, return and reopening the same
  snapshot after restart were checked. This run predates the latest review fixes.
- **Review v6:** each distinct table comparison is reviewed separately. A missing citation
  withholds the comparison and dependent assertions, not unrelated evidence. Unchanged
  approved comparisons can be reused; the final wording still requires review. PDF spacing
  assists numeric lookup without changing the source or establishing semantic support.
- **StateMemBench (live, resumed from the same 118 claims):** retained comparisons
  rose from 16/21 to 17/21, including 3/5 to 5/5 for Table 15. Both reports were partial.
  Table 15 was checked manually, not automatically rendered as a full grid.
  This is not a controlled attribution to code alone. The later Table 4/11 fix made one
  more candidate eligible for review **offline**, not approved. GroupMemBench was replayed
  offline only after the fixes.
- **App checks:** the synthesis identifies its snapshot and review limits. First-time
  completion links from the ledger without interrupting reading. Explicit provider context
  rejections reach the App. The packaged smoke check exercises both tokenizers offline.
- **Synthesis v6:** Sol High and Astra Medium each organized the same 215 facts once.
  Both responses passed reference validation. The separate multi-paper runs below
  used Astra 6.3 Medium. They did not repeat discovery or constitute a full App run.

| Saved topic | Papers / facts | Relations | Judgments citing multiple papers / total | Questions | Cited facts / excerpts checked |
| --- | ---: | ---: | ---: | ---: | ---: |
| Agent Memory | 5 / 375 | 7 | 6 / 6 | 5 | 50 / 122 |
| Semantic Query Processing | 3 / 351 | 4 | 4 / 6 | 5 | 56 / 133 |

Offline checks matched each distinct reference used by a relation, judgment or question
to the original report hash, claim pointer, text and ordered source passages. This tests
attribution, not whether the interpretation is correct. A useful distinction from the
second run: agreement with a full rerun is not the same as accuracy against external labels.

**Synthesis v7 (offline comparison):** requests now group facts by paper version and
keep report provenance local. Token estimates are diagnostic, not an input limit.
The four-paper request (EvoMemBench, HEAMS, MemoryArena and Beyond Recall) fell from
521,204 to 376,616 characters. The five-paper request fell from 462,510 to 321,715.
All 760 facts and 1,608 ordered passage references matched their originals.

**Synthesis v7 (one live run):** Astra 6.3 Medium organized the four papers' 385 saved
facts in one request. It returned 8 relations, 6 judgments (5 citing multiple papers)
and 5 questions. Their 53 distinct fact references and 161 passage uses matched the
saved reports. One useful distinction: withholding an answer after a deletion request
does not establish that the underlying records were erased. This run did not repeat
discovery or reading, test the full App workflow or establish a general capacity limit.

**Native evidence navigation:** the Semantic Query Processing replay improved from 12/56
to 56/56. SemBench web links still resolved (12/12); HoldUp (14/14) and SemMV (30/30)
now match local PDFs by content hash without exposing a file link. All 56 wrong-source
controls were rejected. Old reports need no migration.

**2026-12-15 checkpoint.** PR #4 merged after PR #3. The following changes are in
the [v0.4.0b1 limited beta](releases/v0.4.0b1.md), not in the v0.3.0b1 download.

- **Stage 1 implemented:** shared model budget presets, onboarding and new-topic creation,
  topic schedules with explicit delivery choices, and grouped settings. A planning preset
  is not a measurement of the provider's context window.
- **Stage 2 implemented:** single-paper reading from links or local PDFs, shared topic
  navigation, indexed report previews, and direct paper navigation from the overview.
  The reader supports side-by-side evidence when space permits.
- **Mixed Chinese dailies (offline):** the App can open the final-reviewed subset as
  partial and local only. The six saved papers across two topics were replayed with one
  simulated omission at a time. The remaining text, citations and evidence matched;
  MemGuide separately exercised two inline tables. These are display checks, not evidence
  that the original runs failed or that a model made better decisions.
- **Agent Memory (live, before the table fixes):** the App stopped at local verification
  input estimation, not a provider rejection. An isolated continuation with larger batches
  reused both readings. Neither paper qualified for the daily report. The separate partial
  briefs retained 10/41 proposed comparisons for Beyond Recall and 7/14 for MemoryArena.
- **Table evidence (offline):** 19 more Beyond Recall facts became eligible for review,
  not approved. PDFKit and Poppler agreed on row, column and value for 237 cells in Beyond
  Recall and 188 in MemoryArena. The latter's four blank cells remain absent; its incomplete
  grid informs reading, not direct comparison approval. Old model decisions were not reused
  for changed bindings.
- **Stage 3A implemented (CLI):** grouped Reader, Writer and Verifier flags; retained
  `--localization-*` aliases and independent auxiliary routes. Evaluation previews now show
  the same Reader fallback as execution when no Verifier is configured. The example YAML
  keeps the same six routes. Invalid configured routes no longer silently fall back.
  Scheduled commands still read the referenced YAML at runtime.
- **Branch review (offline):** printed group labels take precedence over proximity, and
  a table-wide separator ends inherited row labels in two-column stubs. The 237 and 188
  cells above were unchanged with both extractors. The same publication check now excludes App single-paper
  drafts from Archive, Zhihu, email and WeChat. Reversing the direction of a printed rule or
  rectangle does not change its bounds. Pen moves alone do not divide a table.
- **Still open:** the live effect on Beyond Recall and MemoryArena, and manual desktop checks.

## Near-Term Execution Order

Check the same public paper links with the VPN off when available. The earlier
proxy check did not exercise a physical VPN disconnect.

1. **Manual acceptance:** check physical keyboard and mouse input, clipboard
   shortcuts, focus return, VoiceOver and accessibility settings. Verify access
   to existing credentials on upgrade separately from the isolated data check.
2. **Distribution:** check first launch after a browser download on a separate
   Mac. Local signature verification does not establish Gatekeeper acceptance.
3. **Next normal use:** check whether a new paper changes a conclusion or only
   its wording. Follow the citation back to the original comparison and check
   the conditions under which it pays off. Live partial email remains untested.
4. **Later:** evaluate cross-paper overstatement and missed counterevidence before
   adding any routine review call. Compare snapshots when new material changes a judgment.

## Papers: Explore

Explore combines classification and relations. Groups explain membership; only saved
relations connect papers. The ledger remains topic-wide. In v0.5.0 the two views are separate.

Offline replay of three saved snapshots resolved all 319 Explore references (646 excerpts)
to the expected report, claim, quotes and locations, counted per snapshot. A native click
test switched relations for one paper pair, opened evidence unique to the second relation
and returned to the paper. This checks navigation and attribution, not the AI's reasoning.

## v0.6 focused research

Can the selected papers distinguish forgetting from a failure to retrieve information?
Let readers ask a question like this using saved evidence, without another search or deep read.

- **A. Select materials.** Use eligible paper versions from knowledge coverage, not report
  titles or ledger presence. Allow a single version. Selecting A from a daily with A and B
  must exclude B from model input. Attribute gaps only where recorded; a partial report
  does not mean each paper is incomplete or that the authors omitted an experiment.
- **B. Run and save.** Reuse organization with a question and one-run model choice
  (default: Reader). Save each study separately, even if all papers were selected.
  Preserve the full-topic snapshot, coverage and v0.5 snapshot integrity checks.
- **C. Reopen and verify.** Find saved studies by question and date, even before the
  first full-topic synthesis. Synthesis and Explore follow the selected study; the
  ledger always covers the topic. New readings do not automatically rewrite either
  a study or the full-topic synthesis.

Offline replay used archived outputs for Agent Memory (4 papers) and Semantic Query
Processing (3 papers), not fresh model responses. Two-paper and all-paper studies reopened
in a separate process without replacing either topic snapshot. The native reader resolved
578 references and 1,151 excerpts across the two all-paper replays. Two older v0.5
snapshots passed the existing integrity checks. These checks cover scope and provenance,
not the quality of a new answer or a full installed-App run.

**Live App acceptance (2026-12-19, before the time display fix).** Two Astra 6.3 Medium
studies repeated the earlier questions with identical saved inputs and the new answer format.
No search, deep reading or delivery ran. MemGuide and MINTEval distinguished retrieval
from task success without treating different baselines as a causal test. SemMV and
Holistic Data Understanding separated reuse errors from model errors using a proposed
two-ticket counterexample. The second answer grew longer; two samples do not establish
a general quality improvement.

Across the two runs, 46 cited facts and 109 excerpts matched the saved reports, counting
judgments, questions and relations. Native navigation reached MemGuide p. 5 and Holistic
p. 1 and returned with evidence expanded. Both studies reopened after restart with
identical graphs. Neither full-topic pointer changed. These checks do not certify
the inferences or test an upgrade of a personal workspace.

Isolated native replay found saved studies on cold start without a full-topic snapshot.
Switching studies kept Explore open and left topic coverage unchanged. The two studies
resolved 46 references to 107 excerpts. A click through to MemGuide page 7 and back
preserved the expanded evidence. This verifies attribution, not the inferences.

## Research follow-up

Use the saved MemGuide v2 reading and its PDF. Can a reader explain why fewer turns need not
mean more accurate slot predictions, check the four paired comparisons in Table 3 and identify
where the result may not generalize?

- **Writer follow-up:** the [MemGuide comparison](chinese-publication.md#research-brief-v2)
  used pre-review drafts. On the next fresh reading, check whether the Reader selects baseline
  qualifications alongside the result and whether the final prose explains the contrast without
  repeating the attached columns. A partial report on a different paper does not establish
  that the original AutoTOD footnote is now selected.
- **Writing and review:** check whether a reader can explain the key comparison, its conditions
  and limits from the opening. Rewording is a new candidate, not an approved paragraph.
  Keep source conflicts visible. Do not ask renderers to write interpretations or fill empty sections.
- **Evidence and composition:** reuse existing paragraph links. Only project a comparison
  when its methods, metric, conditions and values are explicitly bound. Otherwise keep the
  approved prose. A same-paper image or word overlap alone does not establish relevance;
  keep figure identity, caption and reuse status separate from paragraph approval.
- **Presentation:** compare an App reading with on-demand quotes against a narrow WeChat
  article with visible page/table references. Check that the same qualifications survive
  without clicks. Keep editorial mockups and manual PDF crops out of publication; they do
  not demonstrate automatic extraction, native implementation or WeChat delivery.

### Normal-Configuration Research Acceptance

Keep the saved partial report from `6f23f39` as the CLI baseline. The Reader-only comparison
did not exercise final review. Sol was an explicit choice on LongMemEval, not a new default.
For a fresh end-to-end sample, choose an unread paper and use the
[acceptance checklist](research-judgment-acceptance.md).

**DocETL evidence follow-up:** revisit contract accuracy (Table 2), game reviews (Table 4),
declassified articles (Table 5), and BioDEX (Table 6) only when the missing comparison matters
to a research decision. Bind the exact metric, method and value against the original table.
Do not rerun the paper just to fill these gaps.
Revisit LOTUS c35 on the same basis. See [earlier evaluations](acceptance-history.md#earlier-model-evaluation-roadmap-2026-10-29).

## Deferred work

- **Partial email and rollback:** opening a v0.9 workspace in v0.8 during an
  interrupted send can lose confirmation and block the queue, or leave a sent
  message marked unknown. Test both recovery paths before supporting in-place
  downgrades. For now, restore the pre-upgrade backup and check the recipient's
  inbox before resending if delivery is uncertain.
- Improve figure extraction, topic ranking and runtime cost when repeated runs show a problem.
  Do not weaken evidence requirements to reduce latency.
- Compare more providers and topics before changing defaults. The three-model setup has
  [offline coverage](acceptance-history.md#model-selection-and-partial-daily-readings-2026-12-15), not a live end-to-end result.
- Incremental knowledge organization, automatic model selection and weekly aggregation are
  separate projects. There is no `run weekly` command.
- App schedules can already request WeChat drafts and private email. Defer more scheduled
  channels and CLI automation until there is a demonstrated need.

## Non-Negotiable Quality Rules

- `paper.md` and daily public reports may only use supported claims with complete evidence anchors.
- Valid support IDs are not paragraph approval. In the final-reviewed Chinese path, only approved
  paragraphs become prose. Do not fill gaps with raw claims or unreviewed Reader explanations.
  Localization cannot add or replace support IDs. Never infer missing links in older reports.
- `review_report.md` may contain weak evidence, warnings, rejected claims, and follow-up actions; it
  is an internal audit artifact, not the reader-facing report.
- Readability must never weaken evidence requirements.
- Renderer code must not invent research claims. It may reorganize verified claims, but it must not
  add new facts, interpretations, URLs, rankings, or critiques.
- Model-generated URLs are not publishable links. Public links must come from source candidates or
  verified source metadata.
- When evidence is partial, missing, or only semantically similar, the claim stays unpublished.

## Paper Report Requirements

- Users can choose `--language en` or `--language zh`.
- English mode writes the report body in English.
- Chinese mode writes the report body in Chinese, while evidence quotes remain in the original
  source language.
- Reports should be accurate first, then readable:
  - Lead each major section with one concise core judgment.
  - Explain problem, motivation, solution, experiments, related work, limitations, critique, and
    essence.
  - Use plain-language examples only after the technical claim is evidence-backed.
  - Separate author-reported claims from system-level conclusions.
  - Avoid vague abstract-style prose when concrete verified claims are available.
  - Chinese reports should be natural and concrete, without template summaries or promotional
    phrasing. English reports should avoid hype, generic conclusions, vague attribution, and
    promotional tone.
  - Readability edits must preserve numbers, formulas, technical terms, benchmark names, metrics,
    source URLs, and exact evidence quotes.
- `deep_reading.md` can remain a researcher audit note; `paper.md` should be suitable for careful
  human reading.
- WeChat HTML should read like a long article rather than a raw audit page:
  - Include a top contents list instead of relying on unsupported fixed sidebar behavior.
  - Put selected papers in a dedicated deep-read section.
  - Keep non-deep-read papers, repos, and web context as links plus conservative gists.
  - Prefer self-drawn explanatory diagrams when they are grounded in verified readings.
  - Original paper figures require same-paper attribution, license metadata when available, and a
    real source asset or conservative crop; full PDF pages must not be used as figures.
