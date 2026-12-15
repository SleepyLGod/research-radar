# ResearchRadar roadmap

The goal is to help a reader decide what a paper establishes and check the evidence.
Delivery is optional. [Previous acceptance records](acceptance-history.md#workspace-and-beta-checkpoints)
describe their own revisions, not today's backlog.

## Current State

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
- **Still open:** live impact of the table fixes, a normal App report and manual desktop
  checks. See [execution order](#near-term-execution-order).

## Near-Term Execution Order

1. **Measure the table fix.** Check input estimates first. With separate approval, compare fresh
   readings of the two saved PDFs with their baselines, without discovery or delivery. Check
   which comparisons have the right row, column, conditions and source, not just the count.
2. **Check ordinary use.** On the current App, complete a normal daily run, open it from
   Overview, check paragraph citations against the originals and reopen it after restart.
   Replaying a saved reading does not establish that the full path works.
3. **Deferred for the limited beta, still required before a stable release:** verify physical input, focus return,
   VoiceOver, display changes, accessibility settings and downloaded-app Gatekeeper behavior.
   Packaging and release are separate decisions.

## Research follow-up

Use the saved MemGuide v2 reading and its PDF. Can a reader explain why fewer turns need not
mean more accurate slot predictions, check the four paired comparisons in Table 3 and identify
where the result may not generalize?

- **Writer follow-up:** the [MemGuide comparison](chinese-publication.md#research-brief-v2)
  used pre-review drafts. On the next fresh reading, check whether the Reader selects baseline
  qualifications alongside the result and whether the final prose explains the contrast without
  repeating the attached columns. A partial report on a different paper does not establish
  that the original AutoTOD footnote is now selected.
- **Writing and review:** explain the task with a concrete example, then the mechanism, result
  and limits. Rewording is a new candidate, not an approved paragraph. Keep source conflicts
  visible. Do not ask renderers to write interpretations or fill empty sections.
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
