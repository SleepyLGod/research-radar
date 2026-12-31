# Complete Reader Inputs and Table Evidence

Historical offline validation of shared Python changes, updated 2026-11-01. Offline verification only;
no new model, search, credential or delivery request and no App/package update.

## Responsibility Boundaries

The input builder decides what source text is actually supplied. Evidence handling
preserves literal source context and checks simple, unambiguous row/column bindings.
The Reader interprets that material; the Verifier evaluates whether it supports the
complete claim. Neither prompt instructions nor valid JSON establish factual accuracy.

This slice builds on the [fixed-response quality audit](reader-chain-audit.md).
It does not automatically repair that audit's disputed scientific conclusions.

The latest offline boundary repair distinguishes explicit names/versions from ordinary
hyphenated descriptions and symbolic parameters. Local quote/numeric/identity checks remain
necessary, but a successful literal match is not semantic verification. Existing Verifier
review still determines whether the exact assertion follows, including method roles and
experimental qualification. Self-dependencies fail the method structure contract; a true
setting is not automatically an action. See the
[historical evidence/role boundary](chinese-publication-history.md#local-evidence-and-method-role-boundaries-offline-repair).

## Reading Input

- Recognized numbered/named sections and conservative title-shaped boundaries split
  page text into smaller source-addressed excerpts. Continuations retain their section
  role instead of being reclassified from the frequency of words on each page.
- Section headings only index the text; they no longer decide what is retained. The
  complete `Artifact.text` is supplied once, with inline source-block labels for new Reader
  calls. Removing the labels reconstructs every original character, including page markers,
  whitespace, references and appendices. Stored text remains unchanged. The fixed 24,000-character selection and
  role-sharing algorithm have been removed. An explicitly supplied character cap
  rejects the whole input instead of returning a shortened packet.
- Section-index warnings mean a heading was not identified, not that text is missing.
  A caller-supplied packet with different source text is rejected before a model call.
- Daily and single-paper pipelines save `paper_reading_inputs.jsonl` before invoking
  the Reader, including on a later reading failure. It records source identity, full
  text, warnings and section coverage. Completed Reader attempts include their input estimates.
  It contains no credentials and adds no model call.

Complete extracted text is not visual PDF inspection or proof of semantic coverage.
Extraction can still lose table layout, figure labels, or text embedded in images.

New Reader evidence selects one literal `source_id` from prebounded blocks bound to the exact
URL and text; the program retrieves the original quote and location. The actual single-paper
schema enumerates the offered IDs once. Blocks follow existing section/numeric-row boundaries,
blank lines and line lengths. One block is at most 1,200 characters on one physical page,
with separate selections for discontinuous support. The model does not calculate endpoints
or character counts. Bracketed IDs and obsolete start/end selections are rejected, not repaired.
This is an evidence-span bound, never a full-input cap. The existing Verifier must still judge
entailment, table interpretation and experimental conditions. See the
[source-selection and named-material contract](chinese-publication-history.md#bounded-source-selections-and-named-method-materials-offline).

Offline checks against complete MemConflict and MemGuide sources preserve 116,752 and 74,344
characters, with 217 and 174 offered blocks. Their maximum block lengths are 1,200 and 1,199
characters. These counts describe the current extracted input, not measured model quality.
The existing Verifier still receives the complete source: selecting a real block establishes
provenance, not the truth of an assertion or the semantic role of a named material.

Reader requests, including format repairs, are measured without truncation. A missing
capacity (`capacity_unknown`) or an estimate above it (`exceeds_estimate`) is **not** an
admission failure. Optional `model_providers.<provider>.reader_contexts.<exact-model>`
overrides require positive integer capacity and reserves that leave room for input.
Planning uses the larger of the output reserve and configured `max_tokens`; it never
changes the requested output limit.

Structured review groups targets by their exact sources. When a group looks too large,
it first shares repeated evidence, then packs smaller target batches with the same full
sources. A single indivisible target stays intact. If the common input alone exceeds
the estimate, send one compact group rather than repeating the source per target.
Unstructured review keeps its single request. Provider failures, truncated answers and
missing decisions remain failures; an estimate cannot authorize a claim.

**v1.0.6:** Structured review uses fixed-width target IDs within each
batch. The prompt and response schema use the same IDs. The engine validates
each decision against the evidence offered for that target before restoring
its content-bound identity. Receipts retain the raw reply and target order;
earlier receipts with full IDs still replay without a conversion.

The estimator counts complete rendered messages and any response-format constraint
before adding the declared output and overhead reserves. The audit separates
`input_utf8_bytes` from `input_tokens_estimate` and identifies the `measurement`:

- Built-in Codex routes use [o200k_base](https://github.com/openai/tiktoken/blob/main/tiktoken/model.py)
  as a planning proxy, not a confirmed vocabulary for every CLI model.
- Hosted DeepSeek Flash uses a local DeepSeek V4 text tokenizer. The
  [official V4.1 reference](https://github.com/deepseek-ai/DeepSeek-Recipe/tree/main/static/tokenizers/v41)
  shares its base vocabulary and merges; special tokens and segmentation can differ.
- Other models and custom endpoints retain the conservative UTF-8 byte estimate.

Both vocabularies ship with the engine; counting needs no network or credentials.
Explicit capacity overrides on built-in routes retain the same estimator. Counts are
**not billed usage or a guarantee of acceptance**: hidden prompts, chat framing and
reasoning still require reserves. Estimates never shorten the input.

### Built-in planning budgets (2026-12-13)

| Provider and exact model | Context | Output reserve | Overhead reserve |
| --- | ---: | ---: | ---: |
| codex: gpt-6-luna, gpt-6.3-astra | 258,400 | 65,536 | 8,192 |
| codex: gpt-6.1-terra, gpt-6.2-sol | 475,000 | 65,536 | 8,192 |
| deepseek: deepseek-flash | 1,000,000 | 131,072 | 8,192 |

Codex: local CLI 0.177.1 model catalog snapshot (2026-12-13), default context
272,000 or 500,000 times 95% effective allocation. Not the maximum selectable
window or a measurement of a particular account. Applies to the built-in
`codex` provider, kind `codex_cli`, executable named `codex`.
DeepSeek: [previously recorded model table](chinese-publication-history.md)
for the hosted alias at `https://api.deepseek.com/chat/completions` only
(`deepseek`, `openai_compatible`); not refreshed by this offline change.
Reserves are project planning choices, not output caps. Use an explicit
override for a smaller deployment or a different output setting.

The CLI and App engine resolve presets in memory; the offline model catalog
also supplies them to the App. An explicit pair wins, including on upgrade.
No configuration is rewritten. A model without a preset or override has no assumed capacity.

Codex receives UTF-8 input through `codex exec -` stdin, not a large command argument;
its configured executable/arguments, sandbox, timeout and process-group behavior remain.
Full-input messages naturally have different cache keys from old excerpt messages;
identical complete requests still hit, and existing cache files are not changed/deleted.

## Complete-Input Offline Acceptance (historical, before advisory estimates)

Both saved full texts were passed through the production Reader and local evidence chain
with fixed historical responses, then repeated through the existing cache. MemConflict's
116,752 characters and MemGuide's 74,344 characters were present verbatim in outgoing
messages, including their previously omitted portions. The complete rendered input sizes
were 141,696 and 94,913 UTF-8 bytes, respectively, with the current instructions/index.
These are bytes, **not billed tokens**. Tests used explicitly synthetic capacity/reserve
declarations; they are not claims about GLM, Codex or DeepSeek limits.

Under the former hard gate, unknown/insufficient capacity produced zero Reader requests; oversized Codex Unicode input
was delivered unchanged to a local test executable through stdin. Production daily/paper
tests then covered initial budget rejection and repair rejection after one malformed response:
the latter retains the preceding attempt and never claims the run made zero calls. The
existing Anthropic 4,096-token output setting also participates in the reserve check,
including through the cache, without changing its requested output limit.

Code verification: 1,435 Python tests passed; two existing opt-in frozen-engine tests remain
skipped. The private saved-two-paper acceptance passed two additional cases. Ruff, privacy
and diff checks passed. The original 31 saved files, App/bridge sources, unrelated pending
work, HEAD and Git index were retained. No live service, credential access or App build
was performed. Native full-input operation, endpoint acceptance, model reading quality
and real-process cancellation remain unverified by these offline results.

## Table Context

The shared extractor handles literal numeric row blocks, not arbitrary PDF tables.
It preserves a bounded set of exact header, row and caption/note source spans. A distant
quoted row can keep its header without concatenating the intervening table into a fake
continuous quotation. The original evidence quote is unchanged.

For regular single-header layouts with unique column labels and consistent numeric
cells, checks bind an explicitly named metric to its column. Column checks do not depend
on capitalization of the method name. Values present in another column of the same row
do not support the asserted metric. Clauses mixing multiple metric assertions are
ambiguous and must be split rather than bypassing validation.

One quotation cannot silently combine different pages, headers or model groups and
inherit the first header's column order. Same-table multiline quotations remain valid.
Cross-block bindings are rejected rather than inferred. Model/group labels and footnotes
are supplied as source context, not claimed as automatically validated semantic roles.

The previous literal-quote, method-row, numeric and source-identity checks still apply.
Irregular spacing, merged decimals, multi-level/duplicate headers, compound cells and
unclear layouts are not reconstructed. Ambiguity is reported; there is no table-specific
model retry, method whitelist or fallback service.

## Targeted Reader and Verifier Instructions

**v1.0.2:** Some PDFs emit both the individual text runs of an
embedded figure and their combined text during extraction. The spacing pass
counts that text once and uses its numeric offsets only if the runs reproduce
the original page exactly. A trailing spacing adjustment on an empty text run
inside the figure must not split an identifier on the parent page. Spacing can
help locate a number, not establish which model, metric or baseline it belongs to.

**v1.0.3:** A percent or multiplication sign can identify a quantity joined
to the preceding word in PDF text. The claim need not repeat that word. A match
only sends the value for semantic review; a changed number still fails.

**v1.0.5:** A small percentage written in words in a cited passage
(for example, `two percent` for `2%`) can also go to the Verifier. This is
not an approval or a conversion of the source text. It cannot account for
a different percentage or another missing value in the same claim.

The Reader must distinguish missing input from paper-wide absence, preserve experimental
units/conditions and cite comparison headers plus both baseline and target rows. Supplied
prose/table/figure discrepancies must remain unresolved rather than selecting a preferred
number. Existing JSON structure and evidence requirements are unchanged.

The Chinese Writer should state shared conditions once and separate findings
that depend on different assumptions. For example, a sample used to profile
candidate implementations is not the evaluation set. If a necessary condition
is missing, the dependent finding is withheld. The final review assesses each
paragraph as written; it does not salvage individual sentences from a rejected one.

**v1.0.3:** When a text-based result lacks a necessary condition, the comparison
stays out. A separate, approved method or limitation paragraph can survive if it
explicitly covers its supporting facts and those facts are independent of the
evaluation. This does not relax table checks or reinstate rejected paragraphs.

**v1.0.5:** An unresolved table with no bound observations need not
block a separately verified statement from its caption, such as which
latencies were assumed rather than measured. The source, location and quote
must match. Missing prerequisites and conflicting evidence still block the
claim. The paragraph needs its own final review; the caption cannot supply
missing cells or authorize a comparison.

For positioned tables, the printed column starts, row labels and horizontal
rules must agree before grouping rows. A nearby caption cannot supply another
table's number. A percent sign in a row or column label can identify the unit,
not the metric. The Verifier must still confirm the interpretation.

An independently supported measurement can survive a missing peer comparison
only with its own exact, confirmed table evidence. A setup or mixed-role fact
cannot use this exception. Incomplete comparisons stay out of the report.

### Tables and original figures

**Unreleased:** Positioned tables recognize values ending in ×. Small differences
in header glyph widths are allowed only when the cells themselves align. Shorter
row labels in older excerpts are for display only: the reader does not reconstruct
missing cells. Highlighting an identifier in a quote does not create a new evidence
binding.

Daily and individual readings share optional figure extraction. When no usable
source figure is available, the extractor can use a located region of the acquired
PDF. An uncertain region is skipped. An illustration cannot establish a claim.

The local crop record stores the page, optional bounds and hashes of the PDF and
preview outside the publication draft. The reader checks the source and both
files before asking the PDF helper to render an image up to 3,200 pixels on the
long edge. This is a raster rendering, not unlimited vector zoom. Missing or
changed originals leave the preview usable. For historical reports, a separate
figure index is tied to the draft hash, claims path and source. It adds no
paragraph citations and does not rewrite the report or review receipts.

### Reusing verified facts

New topic syntheses and focused studies match public facts to explicit supported
decisions bound to the original claim and evidence. A public paragraph alone is
not a receipt. The match uses fact text and ordered source URLs, locations and
quotes, not the position of the fact in a report. Old snapshots remain readable.

`topic-knowledge:17` sends the question, paper identifiers, titles, source URLs,
available gap categories and all eligible fact texts under short reference IDs.
The local snapshot retains the original excerpts and report pointers. Resolving
a citation checks attribution, not the validity of a cross-paper inference.

**v1.0.6:** Only a new whole-topic response may omit an otherwise valid
`synthesis` entry with an explicit `ref_ids: []`. The engine never supplies
citations. An originally empty synthesis remains valid, but dropping every
proposed judgment fails the update. Missing fields, invalid IDs and invalid
graph or open-question references still fail validation. The exception does
not apply when reading snapshots or generating focused studies.

The Verifier checks the entire assertion, including method/model, baseline, metric,
conditions, aggregation and outcome stage where relevant. Table extraction labels do
not mean semantic approval. Conflicting supplied evidence or insufficient comparison
context requires `needs_review`; author attribution is not a resolution of a conflict.
Existing status values, failure handling and non-promoting decision rules are reused.

The subsequent [structure/context/paragraph-review slice](reader-output-reliability.md)
supplies full source-addressed extracted texts and exact paragraphs in that same Verifier
stage. Local estimates guide batching, not admission. Reader evaluation conditions
are unverified proposals, not public facts. Only explicitly reviewed, still-bound paragraphs
appear as structured Chinese report prose. This is not automatic cross-paper reasoning
or a guarantee of model accuracy; translation does not inherit paragraph approval.

## Earlier Bounded-Input Acceptance (Historical)

Saved MemConflict/MemGuide artifacts and fixed historical model responses provide the
before/after comparison. A source-backed checklist records newly present and still absent
passages; broader page coverage is not counted as better semantic reading. The new packet
can recover sample-size/limitations or construction restrictions while losing a passage
that the previous selection happened to include. These trade-offs remain explicit.

Synthetic layouts cover numbered and unnumbered headings, mixed sections on one page,
continuations, references/appendices, scarce budgets, captions above/below tables, distant
headers, model groups, swapped rows/columns, lowercase method labels and cross-block quotes.
Production-path tests check input persistence before Reader failure and review downgrades
through public composition.

Verification: 1,415 full Python tests passed, with two existing opt-in frozen-engine tests
skipped. Ruff, privacy and diff checks passed. The two code-review findings about lowercase
method/column bypass and cross-block header reuse were reproduced, fixed and independently
rechecked; the bounded independent set passed 98 tests. These counts describe code checks,
not research quality or new model acceptance.

Replaying a saved verifier decision proves only decision-handling behavior. A canned
reviewer in tests does not prove contradiction detection, and historically unreviewed
claims do not become independently verified during replay. Raw translation responses
were not retained in the historical run; normalized saved display fields are used for
that part of the comparison. Source reports and original audit outputs remain unchanged.

Before claiming better research quality, a separately authorized real run must check
whether the Reader uses the newly supplied material and whether the Verifier correctly
handles qualification and conflict. The full-input change described above supersedes the
historical excerpt selection, not these semantic quality limitations. No extra model
stage or automatic section processing is introduced.
