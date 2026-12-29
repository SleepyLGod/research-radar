# ResearchRadar Usage Guide

This guide keeps the longer operational notes out of the README. It covers local setup, model
routes, daily runs, WeChat drafts, scheduler installation, and privacy checks. For custom model
vendors and local servers, see [Provider Configuration](providers.md).

[Setup](#setup) · [Models](#model-routes) · [Daily](#daily-research-run) · [One paper](#single-paper-run) · [Archive](#public-archive-and-rss) · [Zhihu](#zhihu-manual-export) · [Email](#private-email) · [WeChat](#wechat-drafts) · [Scheduling](#local-daily-draft-scheduler) · [Evidence](#evidence-boundary)

## Setup

For the native menu-bar App, use the [App download and guide](macos-app.md). It includes its Python
engine and does not require the CLI. The steps below install the CLI from the published
`v0.6.0` source tag; no standalone CLI executable, wheel or PyPI package is included.
You need Git, Python 3.12+ and `uv`.

Clone into a new directory, install runtime dependencies, and create local config:

```bash
git clone --branch v0.6.0 --depth 1 https://github.com/SleepyLGod/research-radar.git
cd research-radar
uv sync --locked
uv run research-radar init
```

This pins the source version; do not copy these commands into an existing configured checkout.
For development and tests, use `uv sync --locked --extra dev` in your checkout instead.
Building the App is a separate developer workflow described in the [App guide](macos-app.md).
See the [release notes](releases/v0.6.0.md) for the published package and known limits.

`config.example.yaml` is a small public template. Put reviewed topics and daily preferences in
local `config.yaml`. `config.yaml`, `.env`, `runs/`, `data/`, `cache/`, and scheduler outputs are
local-only runtime state. Do not commit them.

In **v0.6.0**, the built-in model routes have
[planning presets](reader-input-evidence.md#built-in-planning-budgets-2026-12-13).
For custom routes or overrides see [the configuration fields](#complete-reader-input).
Declaring capacity is optional. Use `--deep-limit 0` if you only want to skip deep reading.

If an older local config still contains `cadence`, `publishing`, or
`security.encrypt_storage`, remove those keys before running ResearchRadar. Schedule time now comes
from `schedule daily-draft`, publishing remains an explicit command, and ordinary run artifacts are
plaintext local files rather than encrypted document storage.

Check the repository privacy boundary before committing:

```bash
uv run research-radar privacy scan
```

## Secrets

ResearchRadar can read secrets from macOS Keychain or from an explicit local environment file. The
recommended daily path is Keychain:

```bash
uv run research-radar secrets set deepseek
uv run research-radar secrets set xiaomi
uv run research-radar secrets set web-search
uv run research-radar secrets set github
uv run research-radar secrets set wechat
uv run research-radar secrets status
```

`secrets status` prints only `present` or `missing`; it never prints secret values.

For temporary local experiments, commands also support:

```bash
--secret-source env --env-file .env
```

For custom provider instances, store an arbitrary named secret:

```bash
uv run research-radar secrets set-named kimi.api_key
uv run research-radar secrets status --name kimi.api_key
```

### macOS App Keychain Authorization

Entering an API key in the App saves it to Keychain. The system's **Allow / Always Allow**
dialog is permission to read that saved item, not a request to enter the API key again.
Different items or requesting programs may require separate authorization. Use Always Allow
only after checking that the program and credential belong to ResearchRadar; do not allow all
applications or save keys as plaintext to avoid the dialog.

Builds without an explicitly selected signing identity default to ad-hoc signatures. The published
`v0.6.0` App uses the existing local certificate, not Apple notarization. Rebuilding an ad-hoc App
changes its identity, so it can require authorization again. A stable certificate-based
identity addresses that build-identity problem; it does not bypass first-use permission, locked
keychains or item access controls. A local self-signed certificate is **not sufficient** to
preserve Keychain authorization across updates: macOS can still use a per-build `cdhash`
partition in addition to the designated requirement. Our local two-version dummy-credential
test confirmed this restriction. Do not change credential ACLs to bypass it. See
[Apple's signing requirements](https://developer.apple.com/documentation/technotes/tn3127-inside-code-signing-requirements)
and [Apple's Keychain client classification](https://github.com/apple-oss-distributions/Security/blob/main/securityd/src/clientid.cpp).

For developers who already have an approved code-signing certificate **and its private key**, use
its exact 40-digit fingerprint from `security find-identity -v -p codesigning`:

```bash
RESEARCH_RADAR_SIGNING_IDENTITY="<CERTIFICATE_SHA1>" ./script/stage_macos_app.sh
```

To retain an explicitly selected identity on this checkout, put only its public fingerprint in
the gitignored `packaging/macos/signing.local.json`:

```json
{"identity": "<CERTIFICATE_SHA1>"}
```

The signing script's `--identity` overrides the environment variable, which overrides this local
file. Without any of these settings it uses ad-hoc signing. The file contains no private key and
does not change global shell settings; the certificate and private key remain in Keychain.

The assembler checks the identity before replacing the existing App. All nested code and the
outer App use the selected identity; unavailable identities or signing failures stop the build,
without falling back to ad-hoc. Invalid local settings also stop the build.
This option does not create/import certificates, change Keychain ACLs or add notarization,
Hardened Runtime or public-distribution approval. Certificate-backed signing, frozen preflight,
and cross-version authorization are separate acceptance checks; a valid signature does not mean
Keychain will accept an updated executable without another prompt.

## App Report Notifications

In the expanded App, open **Settings > General > Report completion and failure notifications**.
Notifications are off by default, including for existing installations. Only explicitly enabling
this switch can request macOS permission; opening the App, changing a schedule or completing a
task never requests permission. If access was denied, allow ResearchRadar in System Settings >
Notifications and then enable the switch again. Research does not depend on notification permission.

Only newly completed research attempts notify: a usable public deep-read report is ready, or an
attempt failed/interrupted. Empty results, user cancellations and channel-only delivery jobs do
not produce these reminders. Notifications contain fixed localized text and the recorded public
failure stage, not topic text, report content, raw errors, account details, secrets or local paths.
Click a reminder to open its local report or Diagnostics. Switching UI language affects future
reminders, not notifications already delivered by macOS.

The preference is stored in the App's local `state/app-state.json`, separate from research
configuration. Reminders are best-effort: no automatic retry or historical replay after restart;
a notification failure never changes report/job outcomes or triggers research or delivery.
Offline tests use a notification-client substitute and do not establish real system banner or
permission-dialog acceptance. Separate native acceptance with isolated offline reports has verified
the permission prompt, banners and report/Diagnostics click routing; see the checkpoint in
[`todo.md`](todo.md). This does not replace broader report-reading or accessibility acceptance.

## App Diagnostics

In current source, open **Settings → Storage & Diagnostics → Copy redacted diagnostics**
(**Diagnostics** in v0.3.0b1). Paste the result
when reporting a problem. Copying uses the current in-memory state: it does not run connection
checks, read credentials, change jobs, upload anything or send a message.

The JSON includes versions, supported configured model names, the selected topic's latest task
state and recorded stage, fixed error codes and report delivery states. It excludes account
details, secret names/values, topic text/IDs, private paths, report content and raw error messages.
Unknown/custom identifiers are omitted or replaced with fixed placeholders. Engine version is
`not_recorded` when no usable version is already recorded; copying never starts an engine to
look it up. The button confirms copying or displays a local failure message in the current UI language.

## Model Routes

The default quality path is:

- Deep reading: `deepseek/deepseek-flash` with explicit thinking and `high` reasoning effort
- Source gist and report localization: `deepseek-flash` through the same configured DeepSeek provider
- Verification: `codex/gpt-6-luna` with `xhigh` reasoning effort
- Web search: Tavily when the web-search secret is present

In the source macOS App, **Settings → Research models** and onboarding expose three
independent model and reasoning controls. The combination below is an example, not a preset:

| Role | Example | Applies to |
| --- | --- | --- |
| Reader | GPT-6.2 Sol / Medium | Reading, citation repair, source summaries, topic setup and knowledge organization |
| Writer | GPT-6.3 Astra / High | Chinese writing and report localization |
| Verifier | GPT-6 Luna / XHigh | Fact, method and final paragraph review |

GPT-6.1 Terra and DeepSeek Flash are also available choices. Supported levels come from
the local engine, not an account availability check. Changing model keeps the current level
when available, otherwise the menu shows the new model's default. An older engine without
a catalog leaves the current routes visible but read-only. **Test connections** is a separate,
explicit live action that can incur charges.

Auxiliary routes that already differ from the Reader stay independent and are listed as
custom. Knowledge organization uses the Reader directly. Switching verification to DeepSeek
requires confirmation. All-GPT routes need Codex sign-in, not a DeepSeek key; a custom
DeepSeek route or Tavily search still needs its own credentials. In **Full-paper reading
limits**, override a preset or declare capacity for a custom pair. Roles using the same pair
share a declaration; changing model never copies a different model's limits.

CLI YAML is separate. Set `reasoning_effort` on an individual entry under
`models.task_routes` to override the provider's default, for example
`deep_reading: {provider: codex, model: gpt-6.2-sol, reasoning_effort: medium}`.
Omitting the field preserves provider inheritance. For built-in provider/model pairs, the
effective effort must be supported by the selected model, including after a CLI override.
The App writes its own configuration. CLI auxiliary tasks are independent of the Reader;
changing a CLI route does not change the App or global Codex settings. A scheduled CLI
command reads the referenced YAML at execution time.

| Role | YAML key under `models.task_routes` | One-run flags |
| --- | --- | --- |
| Reader | `deep_reading` | `--reader-provider`, `--reader-model` |
| Chinese Writer | `report_localization` | `--writer-provider`, `--writer-model` |
| Verifier | `verifier` | `--verifier-provider`, `--verifier-model` |

Daily users usually do not need route flags. Use the defaults first, then inspect or override
providers only when you are testing another model:

```bash
uv run research-radar provider list --config config.yaml
uv run research-radar provider routes --config config.yaml --mode daily
```

Use `--mode paper` or `--mode eval` to preview those commands. Both require a Reader
route and reuse it for verification only when no Verifier route or override is provided.
An invalid explicit route fails instead of switching providers. The preview resolves
names; provider setup errors such as a missing API endpoint can still surface at startup.
Daily runs instead default missing routes to local. The preview lists configured tasks,
not a call count: English output skips the Chinese Writer and a daily with
`--deep-limit 0` skips deep reading. It does not check credentials or start providers.

Xiaomi is configured as an optional DeepSeek-equivalent OpenAI-compatible provider. It does not
change defaults. To let Xiaomi handle routes that are normally DeepSeek-backed, pass:

```bash
--deepseek-provider xiaomi
```

Kimi, Qwen, Minimax, OpenAI-compatible local servers, Anthropic API, Codex CLI, and Claude Code
CLI use the same provider-instance pattern documented in [Provider Configuration](providers.md).

Task-specific overrides still win. For example, Xiaomi reader only:

```bash
uv run research-radar run paper \
  --topic <topic-id> \
  --url https://arxiv.org/pdf/2604.01707v1 \
  --config config.yaml \
  --root /private/tmp/research-radar-xiaomi-paper \
  --reader-provider xiaomi \
  --secret-source keychain \
  --model-cache
```

<a id="topic-relevance-rules-unreleased-source"></a>

## Topic Relevance Rules

ResearchRadar v0.6.0 supports custom `concept_groups`; the published
`v0.3.0b1` App and source tag do not include this fix. Inside each group, aliases are alternatives.
For custom groups, each positive group must match at least one alias. Names starting with `negative`
are exclusions, not requirements; matching one still prevents a source from being accepted.
A configuration containing only negative groups cannot qualify a paper by itself.

For example, a semantic-query topic can use:

```yaml
concept_groups:
  semantic_operations: [semantic filter, semantic join, semantic aggregate]
  query_processing: [database, query optimization, dataframe]
  negative_security: [SQL injection]
```

This requires both a semantic-operation signal and a data/query-execution signal. Merely
mentioning an LLM or a database is not enough. Use topic-specific aliases rather than generic
terms such as `llm` alone. Matching is deterministic keyword matching, not a model's judgment
that a paper is relevant or correct.

Existing generated/built-in profiles retain their compatibility rule. If any positive group is
named `agent_context`, `memory_mechanism` or `evaluation_signal`, the existing combination remains
`agent_context AND (memory_mechanism OR evaluation_signal)`, with the existing configured
LOCOMO/LongMemEval anchor exception. These historical names are also used by non-memory built-in
profiles; renaming them or mixing them with custom requirements does not opt into the all-groups
rule. Custom topics should avoid these reserved names. Memory benchmark names cannot bypass a
custom topic's required groups.

This rule applies to paper relevance and research-brief repositories. It does not relax source
quality, ranking, full-text checks or claim verification, and does not change implementation-scan
repository behavior. Saved reports and real user configurations are not rewritten.

## Daily Research Run

Run a daily topic report:

```bash
uv run research-radar run daily \
  --topic <topic-id> \
  --config config.yaml \
  --root research-radar-data \
  --limit 5 \
  --deep-limit 1 \
  --language zh \
  --model-cache
```

The command prints `Created run: <RUN_DIR>`. Use that exact directory for later compose and
publish commands. Each attempt gets its own timestamped directory, even when the topic is rerun on
the same day; the manifest stores the report date separately from the attempt ID.

**Discovery diagnostics (unreleased).** OpenAlex and Semantic Scholar distinguish
successful queries (including empty results), failures and skipped queries. They record
HTTP status and error category, not response bodies. After HTTP 429, each connector
can honor one positive `Retry-After` of up to 20 seconds before the next query.
Otherwise it stops that source for this run, retaining earlier results. It neither
retries the failed query nor stops other sources. Only authenticated Semantic Scholar
requests have the additional one-second minimum interval between starts.

**Reading selection (unreleased).** A complete multiword topic name shared by a
query and the paper title or abstract can establish topic fit after relevance
screening. Scattered words do not count. Research briefs try ranked papers first.
If a slot remains, an eligible web link must yield a PDF through the same public
downloader and pass content and full-text checks before reading. A failed probe
is logged, not counted as a failed paper reading. Source gists are generated in
the report language only for displayed sources that need them.

Useful outputs under the run directory:

- `daily.md`: public Markdown report
- `wechat.html`: local preview with local figures
- `wechat_publish.html`: publish-safe WeChat body
- `article_draft.json`: platform-neutral draft source
- `source_selection.json`: selected and skipped source audit
- `review_report.md`: verifier and evidence-gate audit
- `review_findings.jsonl`: structured verifier, evidence, and public writing style findings
- `runtime_summary.json`: stage timing and cache summary

`public_writing_style` findings are non-blocking warnings. They flag template-like public prose or
machine metadata that should not appear in reader-facing text. They do not change claims, evidence
anchors, source links, or publication status.

For repeat smoke runs, `--model-cache` keeps expensive reader/verifier/localization calls local to
the run root.

The cache key adds the full endpoint's SHA-256 digest to OpenAI-compatible cache identity,
alongside existing thinking/effort settings. Switching host, path or query cannot reuse a result
from another endpoint under the same provider/model name. Old entries are not deleted or migrated,
but entries created without endpoint identity will miss; a later run may make additional paid
calls. Codex cache identity and the shared cache-file format remain unchanged. Cache hits without
server metadata do not establish which server model or finish reason produced an old answer.

OpenAI-compatible responses must contain a nonblank text answer. Output-limit completions
(`finish_reason=length`), filtering/refusal, unsupported tool calls and unrecognized finish reasons
fail before caching or reader JSON repair; they do not trigger an additional request. A missing or
null finish reason remains compatible for valid text, but is unknown, not a confirmed normal stop.
Provider metadata keeps the requested model separate from a valid endpoint-reported model name.
Invalid-response diagnostics omit model text and reasoning; normal HTTP errors retain bounded,
redacted diagnostics. These source changes do not update already installed Apps or beta packages.
Malformed UTF-8 is rejected instead of being replaced with unreadable characters. Excessive JSON
nesting is also a standard provider failure. Neither case retries or enters the model cache or
reader repair path. Incomplete HTTP bodies contribute byte counts and a coarse failure state,
not text excerpts, even when the fragment has no recognizable JSON envelope.

### OpenAI-compatible Output Budget (Unreleased Source)

An `openai_compatible` provider may set an optional positive integer `max_tokens`, for example:

```yaml
model_providers:
  custom_reader:
    kind: openai_compatible
    base_url: https://api.example.com/v1/chat/completions
    api_key_secret: custom_reader.api_key
    max_tokens: 32768
```

Omitting this field and setting it to `null` both send no output budget and share a cache identity.
An explicit budget becomes part of cache identity; changing it may incur a new paid request.
This field does not configure Codex CLI or add a control to the App. On reasoning models, the
endpoint may count thinking and visible text against the same budget. A large input context does
not imply an equally large answer budget; increasing the timeout cannot fix `finish_reason=length`.
Truncated answers remain rejected, with no automatic budget increase or repair request.

Optional [streaming reception](providers.md#optional-streaming) is available in
v0.6.0, disabled by default. It passes only a complete, normally finished answer
to the same reader and evidence checks; it does not weaken publication criteria or add live text
to the App. Existing routes and installed packages are unchanged. Enabling it separates cache
identity from non-streaming and can cause a new request on the next authorized run. Offline
transport/pipeline acceptance is not live endpoint or prompt-quality acceptance.

OpenAI-compatible HTTP failure diagnostics include elapsed time, request size and available safe
request settings, plus an allowlist of bounded, redacted response headers when supplied.
The diagnostic host excludes endpoint URL usernames and passwords. Request bodies and
authorization/cookie headers are not logged; response excerpts remain bounded and
redacted, including any echoed API key. HTTP 504 remains a
non-retried HTTP error; a gateway timeout is distinct from the configured local request timeout.

SSE errors now keep a separate `provider_error` block with only bounded, redacted
`code`/`type`/`param`/`message` fields. Error wording is not treated as a machine decision:
only recognized exact codes classify the reported cause, and schema rejection also requires
an actual JSON-schema request. Unknown cases stay `unclassified`. Reasoning, raw events,
answer fragments and embedded model/request bodies are excluded. These errors still fail
without caching, Reader JSON repair or an automatic retry. Existing saved errors that lack
the original fields cannot be reconstructed; this is a diagnostic change, not
a new live NVIDIA compatibility result. Frozen acceptance recorders with their own diagnostic
allowlists must explicitly preserve these new fields before a newly authorized run.

<a id="complete-reader-input-unreleased-source"></a>

### Complete Reader Input

Deep reading no longer selects a fixed 24,000-character excerpt. It sends the complete
available extracted text in one request, or stops explicitly. References, appendices and
page markers remain; this does not repair PDF extraction or prove visual/table understanding.

To guide batching, optionally declare capacity and reserves under the provider using the **exact**
model name. This example shows syntax only: the numbers are illustrative, not verified
limits for any service. Use the actual endpoint/model capacity and suitable reserves.

```yaml
model_providers:
  custom_reader:
    kind: openai_compatible
    base_url: https://api.example.com/v1/chat/completions
    api_key_secret: custom_reader.api_key
    max_tokens: 32768
    reader_contexts:
      your-exact-model-name:
        context_window_tokens: 200000
        output_reserve_tokens: 32768
        overhead_reserve_tokens: 4096
```

These settings are optional for all routes. Use positive integers and leave room for input.
The larger of the output reserve and `max_tokens` informs planning; only the latter is a
requested output cap. Local estimates can trigger structured review batching, never
rejection, skipped targets or shorter papers. A provider may still reject the full request.
The source App exposes overrides under **Input estimates and batching (optional)**.

Full-input cache
keys differ from old excerpt keys, so future authorized runs may incur new calls; existing
cache files stay intact. Codex now receives the full prompt on stdin instead of argv.

See [input and table-evidence boundaries](reader-input-evidence.md). Offline coverage and
cached-response replay do not establish better live reading quality.

### Choosing the Chinese Writer

Use `models.task_routes.report_localization` for Chinese writing.
It is independent of `deep_reading` and `verifier`. To preview a
one-run override without contacting a model:

```bash
uv run research-radar provider routes --config config.yaml --mode paper \
  --writer-provider codex --writer-model gpt-6.2-sol
```

Use the same two flags on `run paper --language zh` or `run daily --language zh`.
The older `--localization-provider` and `--localization-model` names remain aliases. Specify both:
a model name alone does not select a provider. To use `high` for writing while retaining
`xhigh` for verification, set each task's `reasoning_effort` on its configured provider/model
pair. Switching pairs uses the selected provider's default. A route preview is not a capacity or login check.
No default route has changed.

### Reader Output

The shared reader keeps analysis fields as concise research notes and requests an explanation
layer retained for review. Public output retains a paragraph only after an explicit
Verifier decision bound to its exact text and same-paper approved claims; otherwise it uses
verified-claim fallbacks. Valid claim IDs alone do not approve prose. The reader no longer
requests unused perspective questions or a redundant global
evidence index; old results with that index remain readable. Atomic claims, exact source quotes,
supporting claim IDs, experimental conditions and caveats are still required. Rejected judgments
from either the outer response or its deep-reading object are retained as unsupported audit
records, never promoted to public claims.
The Reader marks source-backed data construction, available inputs and outcome measurement on
the facts themselves. These roles guide review and prose coverage, not automatic approval. The existing
Verifier call now receives full extracted paper text and exact paragraphs as well as eligible
claims. Capacity estimates guide how review targets are batched. An unknown or exceeded
estimate does not stop the request or truncate the source. The provider can still reject
an oversized request. Larger complete inputs can increase request cost.

Single-paper JSON Schema preparation is opt-in on a dedicated OpenAI-compatible Reader instance;
normal configuration/routing does not enable it. Hosted NVIDIA enforcement remains unconfirmed.
Strict parsing and evidence checks remain mandatory. See [output boundaries and remaining
acceptance](reader-output-reliability.md). A translated paragraph does not inherit approval for
different English text. For an uncached successful run, English uses one Verifier pass;
Chinese with structured facts uses one fact review before writing and one final review of
the exact Chinese paragraphs and their original supporting facts. Structured Chinese composition
uses one body request per paper, without translating the fact ledger. New daily reports use
original figure captions, with no post-review translation or generated figure explanation.
Reader, search, repair and transport attempts are separate.
In the structured Chinese single-paper brief, paragraphs rejected at final review are omitted.
If other paragraphs pass, the brief is marked partial and the original verified facts remain
in the evidence trail, not as substitute prose. A gap in the method flow alone does not block
supported experiments or limitations. An invalid final response or no approved Chinese prose
still produces no single-paper brief. Structured Chinese daily reading sections and their
standalone Markdown use the same approved prose. Papers without approved paragraphs remain
outside the deep-read count; the Reader's original summary remains in the audit data.
Daily coverage and delivery requirements remain in place. See
[complete integration and offline-quality limits](chinese-publication.md).
For compatible older responses, a prose string in a note-list field is preserved as one list
entry rather than silently discarded; it is not split, rewritten or promoted into atomic claims.

The requested response is one JSON object: `deep_readings` is an array containing exactly one
reading object, and `unsupported_or_rejected_claims` is a separate root-level string array.
The prompt includes a complete JSON-encoded example rather than disconnected field fragments.
Valid legacy object-valued `deep_readings` and unwrapped readings remain readable; top-level
arrays or multiple readings are not silently reduced to their first item. Invalid or unfinished
JSON is rejected, not completed by adding brackets. Syntax diagnostics give line and column
without response text. This clarification does not change the existing model repair-request
policy or guarantee that a model will follow the format.

Optional streaming is available in the shared provider, off by default; this does not
update installed Apps or beta packages. A separately authorized diagnostic completed one saved
paper with the old prompt. A later single request through shared streaming with the revised
prompt completed transport but returned invalid reader JSON, so it did not yield an accepted
reading. The exact earlier HTTP 504 origin remains unproven. Transport completion, JSON validity
and reading-quality acceptance are separate checks; offline envelope tests do not prove live
model compliance.

## Single-Paper Run

**Current source:** App single-paper drafts are for the reader, not for email, WeChat,
Archive/RSS or Zhihu export. A local partial daily preview is not a publication draft
either. Use an eligible daily run for the export commands below.

Use this when you want to inspect one paper without running discovery:

```bash
uv run research-radar run paper \
  --topic <topic-id> \
  --url https://arxiv.org/pdf/2604.01707v1 \
  --config config.yaml \
  --root /private/tmp/research-radar-paper-smoke \
  --reader-provider deepseek \
  --verifier-provider codex \
  --secret-source keychain \
  --language zh \
  --model-cache
```

The paper run writes `paper.md`, `deep_reading.md`, `claims.jsonl`, `review_report.md`, and
evidence artifacts. Public content still comes only from supported claims with complete anchors.
Public writing style warnings may appear in `review_report.md` or `review_findings.jsonl`; they are
audit notes, not an automatic rewrite pass.

## Public Archive and RSS

Export any completed run from its platform-neutral `article_draft.json`:

```bash
uv run research-radar archive export \
  --run <RUN_DIR> \
  --output public-archive \
  --base-url https://research.example.com \
  --site-language zh
```

The export writes:

```text
public-archive/
├── archive.json
├── index.html
├── feed.xml
├── reports/<run-id>/index.html
├── reports/<run-id>/metadata.json
└── assets/<run-id>/...
```

One output directory is bound to the first valid `--base-url` used with it. Later exports must use
the same URL so report canonical links and RSS entries cannot drift across domains. It is also
bound to one site navigation language, selected with `--site-language zh|en`. A report is one daily
research edition and may contain several deep-read papers; `/papers/` is reserved for a future
single-paper knowledge base. The command only builds static files; deployment is intentionally
separate.

Archive and WeChat are sibling outputs from `ArticleDraft`. Archive export does not rewrite
`wechat.html`, upload WeChat media, create a draft, or change scheduler behavior.

### Publish the Archive through Git

After the dedicated Pages checkout has been created once, keep its non-secret settings in the
gitignored local `config.yaml`:

```yaml
archive:
  checkout: /path/to/research-radar-pages
  output_subdir: archive
  base_url: https://example.github.io/research-radar/archive
  site_language: zh
  remote: origin
  branch: gh-pages
```

Run a side-effect-free preflight first. It copies the existing Archive into a temporary directory,
exports the new report there, and validates RSS, canonical links, images, and public-content
boundaries. It does not change the Pages checkout, commit, or push:

```bash
uv run research-radar archive publish-git \
  --run <RUN_DIR> \
  --config config.yaml \
  --dry-run
```

The dry run requires the checkout to match its remote. If it is behind, update it with a normal
fast-forward first; the dry run will not change the checkout on your behalf.

Publish after the preflight succeeds:

```bash
uv run research-radar archive publish-git \
  --run <RUN_DIR> \
  --config config.yaml
```

The publisher requires a clean checkout on the configured branch. It fetches and safely
fast-forwards a checkout that is only behind its remote, stages only `output_subdir`, creates a
signed-off commit, and pushes it. It refuses dirty, diverged, or locally-ahead checkouts instead of
guessing. A successful run writes `archive_publish_result.json`; a failed publish writes
`archive_publish_error.json`. If the export produces no changes, it does not create an empty commit.

## Zhihu Manual Export

Export one completed daily run as a title-free Zhihu article body and a safe local image bundle:

```bash
uv run research-radar compose zhihu --run <RUN_DIR>
```

The command writes `zhihu.md`, `zhihu_export.json`, and `zhihu-assets/` inside the run directory.
Uploading `zhihu.md` alone does not upload the adjacent image directory. In local image mode, use the
asset list in `zhihu_export.json` to upload the images manually.

To give Zhihu public image URLs it can fetch during Markdown import, first publish the images to an
HTTP(S) location, then pass that run-specific image root:

```bash
uv run research-radar compose zhihu \
  --run <RUN_DIR> \
  --asset-base-url https://example.com/archive/assets/<run-id>/
```

The URL is an explicit hosting interface; it is not tied to GitHub Pages. The exporter records
`image_mode` and each resolved public image URL in `zhihu_export.json`. Use the metadata title in
Zhihu's title field and import the generated body once. ResearchRadar does not log in to Zhihu,
store browser cookies, or publish automatically. WeChat and Archive remain independent outputs from
the same `ArticleDraft`.

The Zhihu renderer intentionally uses only two heading levels, flat source lists, ordinary HTTP(S)
links, and compact figure notes. A final real-editor preview is still required because Zhihu may
normalize imported Markdown and fetch remote images asynchronously.

### Manual GitHub Pages deployment

The project archive is currently published at
<https://sleepylgod.github.io/research-radar/archive/>. GitHub Pages is only the hosting layer; the
archive remains a host-neutral static directory.

Use a dedicated checkout of the `gh-pages` branch. Keep it separate from the main development
checkout, add a `.nojekyll` file, ignore `/.archive-retired-assets/`, and keep a small root
`index.html` that links to `./archive/`:

```bash
PAGES_CHECKOUT="/path/to/research-radar-pages"
RUN_DIR="<RUN_DIR>"

git clone --branch gh-pages --single-branch \
  https://github.com/<owner>/<repository>.git "$PAGES_CHECKOUT"

: > "$PAGES_CHECKOUT/.nojekyll"
printf '/.archive-retired-assets/\n' > "$PAGES_CHECKOUT/.gitignore"
cat > "$PAGES_CHECKOUT/index.html" <<'HTML'
<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta http-equiv="refresh" content="0; url=./archive/">
  <title>ResearchRadar 研究归档</title>
</head>
<body>
  <p><a href="./archive/">打开 ResearchRadar 研究归档</a></p>
</body>
</html>
HTML

uv run research-radar archive export \
  --run "$RUN_DIR" \
  --output "$PAGES_CHECKOUT/archive" \
  --base-url https://sleepylgod.github.io/research-radar/archive \
  --site-language zh

git -C "$PAGES_CHECKOUT" add .nojekyll .gitignore index.html archive
git -C "$PAGES_CHECKOUT" commit -s -m "[publish] Update ResearchRadar archive"
git -C "$PAGES_CHECKOUT" push origin gh-pages
```

Configure GitHub Pages to publish `gh-pages` from `/(root)`. To use another repository, point
`--output` at that repository's local checkout and use its public base URL instead. No GitHub API
or hosting-provider code is required.

The manual commands above remain useful for initial Pages setup and recovery. Routine updates can
use `archive publish-git` once the local `archive` config has been reviewed.

## Private Email

### Send From the macOS App

Save and enable SMTP settings and the application password in **Settings → Private email**.
Open a completed report from **Reports** or **Read report**; its email row shows the delivery
state and next recipient. Choose **Send email**, check the sender and recipient in the
confirmation sheet, then confirm. Opening a report or cancelling this sheet never sends mail.
Saved settings indicate local configuration, not a successful SMTP connection.

The App and CLI keep separate configuration files. An existing CLI `config.yaml` does not
automatically populate App SMTP settings; save the same non-secret settings in the App once.
The default Keychain password name is shared (`email.smtp_password`), so an already saved
password does not need to be pasted again. macOS may still request access authorization for
the App's bundled engine; this is different from entering a new Gmail application password.

After a failure, retry only email from the same report. A previously successful send requires
confirmation to send another copy. An unknown outcome requires checking the inbox before
confirming another send, because a duplicate is possible. Changes to the saved destination,
report or send history invalidate an open confirmation. Existing automatic delivery settings
continue to apply to future research; sending an existing report does not run research again.

### Send From the CLI

Private email v1 sends one completed `ArticleDraft` to one personal inbox. It does not manage
subscribers, tracking, unsubscribe links, or campaigns. Add SMTP settings to the gitignored local
`config.yaml`:

```yaml
email:
  smtp_host: smtp.example.com
  smtp_port: 465
  security: tls
  username: you@example.com
  password_secret: email.smtp_password
  from_address: you@example.com
  to_address: you@example.com
  timeout_seconds: 30
```

For a personal Gmail self-send, use `smtp.gmail.com`, port `465`, and `security: tls`. Set
`username`, `from_address`, and `to_address` to the Gmail address you control. Gmail requires
two-step verification and a 16-character App Password for SMTP. Enter the generated App Password
without display spaces; do not use the normal Google account password.

Use `security: tls` for implicit TLS, commonly on port 465, or `security: starttls`, commonly on
port 587. Plaintext SMTP is rejected. Store the provider's SMTP application password in Keychain:

```bash
uv run research-radar secrets set-named email.smtp_password
```

Confirm only that the secret is present; this command never prints its value:

```bash
uv run research-radar secrets status \
  --name email.smtp_password \
  --secret-source keychain
```

Prepare `email.html`, `email.txt`, and safe preview images without connecting to SMTP:

```bash
uv run research-radar publish email \
  --run <RUN_DIR> \
  --config config.yaml \
  --dry-run
```

Send after reviewing the preview:

```bash
uv run research-radar publish email \
  --run <RUN_DIR> \
  --config config.yaml
```

The sent MIME message embeds safe PNG/JPEG paper figures using CID attachments, so it does not
depend on the public Archive and does not expose local file paths. A successful send writes
`email_send_result.json`; failures write a redacted `email_send_error.json`. The same run is not
sent twice unless `--allow-resend` is provided explicitly. Email is not part of the daily scheduler
in v1.

If the SMTP connection drops after delivery starts, ResearchRadar records `delivery_unknown` and
refuses an automatic retry. Check the inbox first; use `--allow-resend` only when a second copy is
acceptable. A dry run writes `email_preview_result.json` and never overwrites the durable send
record.

## WeChat Drafts

### Create From the macOS App

In **Settings → WeChat draft**, save the App ID and App Secret, then choose a cover image.
The App shows a local preview; selection alone does not read credential values or contact WeChat.
Choose **Upload cover**, review the confirmation, and confirm to add the image to the configured
account's permanent material library. The returned media ID is saved for future drafts. This
does not create a draft, change existing drafts or enable automatic delivery.

The App currently accepts PNG/JPEG up to **2 MiB and 40 megapixels** as its own bounded-input
policy; it does not crop, compress or edit the image. The preview and upload use the same selected
bytes. To reuse an existing material instead, expand **Use an existing cover media ID**. Enable
WeChat and save the delivery settings when ready. Saved settings alone do not verify connectivity
or prove that an older media ID is still valid.

An interrupted or unconfirmed upload never replaces the saved cover or retries automatically.
Check the WeChat material library before explicitly uploading again, since another upload may
create a duplicate material. If upload succeeded but local saving failed, use **Save uploaded
cover** to retry only the local save, without uploading again. The selection/preview is held in
memory; after restarting, the saved media ID remains, but the App does not fetch a remote preview.

Open an existing completed report and choose **Create draft** in its WeChat row. Review the
report and saved-cover notice, then confirm. The App uploads the existing report and local figures
through the existing WeChat service. It does not run research again, send email, publish or broadcast.
Opening the report or cancelling confirmation creates no task. Credential presence checks do not
read secret values; the engine may request macOS Keychain authorization when a real task runs.

If creation fails, retry only WeChat from this report. A prior success requires confirmation to
create another copy. For an unknown outcome, check the WeChat draft box before confirming, because
a duplicate is possible. Changing the report, WeChat settings, credentials through App Settings,
or attempt history invalidates an old confirmation. The entry does not change your existing
automatic delivery settings. After creation, inspect the text, figures and cover in the WeChat
backend before publishing manually.

### Create From the CLI

Upload a cover image once and store the returned media id somewhere local:

```bash
uv run research-radar publish wechat-upload-thumb \
  --image docs/assets/research-radar-plus.png \
  --output /private/tmp/research-radar-thumb.json
```

Load the stored id for later draft commands:

```bash
THUMB_MEDIA_ID="$(python3 -c 'import json; print(json.load(open("/private/tmp/research-radar-thumb.json"))["thumb_media_id"])')"
```

Create a draft from a completed run:

```bash
uv run research-radar publish wechat-draft \
  --run <RUN_DIR> \
  --title "ResearchRadar 日报：<topic>" \
  --digest "今日精选 <topic> 相关论文精读。" \
  --thumb-media-id "$THUMB_MEDIA_ID"
```

For local validation without calling WeChat:

```bash
uv run research-radar publish wechat-draft \
  --run <RUN_DIR> \
  --title "ResearchRadar 日报：<topic>" \
  --digest "今日精选 <topic> 相关论文精读。" \
  --thumb-media-id "$THUMB_MEDIA_ID" \
  --dry-run
```

Draft creation is draft-only. ResearchRadar does not auto-publish or mass-send.

## Local Daily Draft Scheduler

Generate a macOS launchd job for a reviewed topic:

```bash
uv run research-radar schedule daily-draft \
  --topic <topic-id> \
  --time 09:00 \
  --config config.yaml \
  --root research-radar-data \
  --thumb-media-id "<wechat-thumb-media-id>" \
  --language zh \
  --model-cache
```

The generator writes the runner, launchd plist, a non-secret `schedule.json`, logs, and
`schedule_state.json` under:

```text
<root>/schedules/daily-draft-<topic>/
```

The scheduler saves the **command**, not a copy of the YAML. The command reads the same
`--config` path on each run. For example, a new Reader route in that file takes effect
unless the command overrides it. The generator pins the Verifier to Codex / `gpt-6-luna`
by default; the effective reasoning effort still comes from the current configuration.
Regenerate to change saved flags or publishing arguments.

Scheduler snapshots also carry the execution safety policy: the daily run has a
six-hour watchdog and WeChat draft creation has a ten-minute watchdog. After changing scheduler
settings or upgrading a snapshot schema, regenerate the schedule with the same root.

Install the reviewed snapshot:

```bash
uv run research-radar schedule install \
  --topic <topic-id> \
  --root <root>
```

Inspect launchd and the last recorded attempt without exposing secrets:

```bash
uv run research-radar schedule status \
  --topic <topic-id> \
  --root <root>
```

Run the exact same schedule once now, without duplicating the daily or WeChat command in your shell:

```bash
uv run research-radar schedule run-now \
  --topic <topic-id> \
  --root <root>
```

The runner holds a non-blocking lock, so launchd and `run-now` cannot execute the same schedule at
the same time. `schedule_state.json` records the last attempt, last success, current or final stage,
run directory, WeChat draft status, and a short redacted error. It does not contain API keys or
publisher secrets. A failed daily run does not proceed to draft creation. Before publishing, the
scheduler also verifies that the daily command returned an existing run below `<root>/runs/` with
an `article_draft.json` artifact.

The watchdog is a last-resort guard against a stuck process, not a model quality budget. On timeout
it terminates the complete daily or publisher process group, records the failed stage, and releases
the schedule lock only after the processes have stopped. Child output reaches the launchd logs as
the command runs; only a short tail is retained in memory for failure reporting. Provider-specific
timeouts continue to apply independently.

Uninstall the job before regenerating an installed snapshot, or when the schedule is no longer
needed:

```bash
uv run research-radar schedule uninstall \
  --topic <topic-id> \
  --root <root>
```

Uninstall moves the installed plist to macOS Trash. It never permanently deletes the file; if
Trash is unavailable, the command fails and leaves the plist in place.

Use a stable private root such as `research-radar-data` for long-running schedules. Avoid
`/private/tmp` for permanent jobs. ResearchRadar does not yet send a separate failure notification;
use `schedule status` when an expected draft is missing.

## Evidence Boundary

ResearchRadar separates internal audit material from reader-facing content:

- `sources.jsonl` keeps full discovery records.
- `claims.jsonl` keeps claim status and evidence anchors.
- Matched evidence retains its original short quote. The reader also supplies bounded,
  source-matched context to the verifier, stopping at detected section/caption/page boundaries.
  These literal excerpts retain benchmark labels and headers. Daily and single-paper review now
  also supply the complete extracted texts without truncation. Context is evidence,
  not an additional approved claim or a reconstruction of an unreadable figure.
- `review_report.md` keeps verifier findings and follow-up actions.
- `readings.jsonl` retains original reader explanations and their support IDs for review;
  localized readings, when generated, remain separate audit material.
- Public reports render supported, complete-anchor claims. A reader
  paragraph does not become publishable merely by naming valid, approved claim IDs: those claims
  may not support its prose. Public sections retain specifically reviewed, still-bound paragraphs
  or use verified atomic-claim text, with empty sections where no approved fallback exists.
  Translation does not inherit approval automatically. This does not rewrite explanations,
  guess support, add model calls or repair malformed JSON.
  Existing reports are not rewritten, and installed Apps are not updated by source changes.

Numeric-anchor checks tolerate observed PDF layout noise, not changed numerical results. A reported
best-of-N rounds/runs/trials result describes trial selection; it is not proof of superiority over
other systems and still needs matching experimental evidence. Missing labels or conditions must
be supported by source context or remain unpublishable. Local anchor eligibility is not completed
model verification.

For English daily deep reads, `--verifier-provider local` skips model review. The
Reader's original matches stay in `deep_claims.jsonl`; without a Verifier they remain
`needs_review` in `claims.jsonl` and cannot make the report `ready`. This does not
change source-only runs. Structured Chinese writing still requires a Verifier.

ResearchRadar does not treat ordinary attribution wording such as `Author-reported` as a
method name that must appear verbatim in the source. Actual named entities and numerical values
still need evidence; an attributed claim is not an independently established fact.

For explicit method comparisons in tables, each method must have its own quoted row, and its
stated values must belong to that row. Names and values cannot be pooled from unrelated rows;
a method visible only in surrounding table context is not a substitute for its quoted row.
The same checks apply when one quote spans several rows. Ambiguous method/value associations
remain blocked rather than guessed. These deterministic checks do not replace verifier review
of metric columns, comparison direction, experimental conditions or scientific meaning.

Web snippets help discovery and ranking. They do not become publishable research claims by
themselves.

## Weekly Reports

ResearchRadar does not currently expose a `run weekly` command. The previous single-run composer
did not aggregate a real week and was removed to avoid promising a feature it did not provide. A
future weekly mode must combine multiple completed daily runs and define its own deduplication and
reporting semantics.

## Validation Commands

For doc-only changes:

```bash
git diff --check
uv run research-radar privacy scan
```

For code changes:

```bash
uv run --extra dev pytest
uv run --extra dev ruff check src tests
uv run research-radar privacy scan
git diff --check
```
